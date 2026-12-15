"""nam_multi.ChainDma's read cost: cycles added to every DMAC0 read while a transfer runs (read_cost, default 0)."""
import nam_multi
from nam_multi import ChainDma, DEN, DMAC0, DMAS, ECEP0, EIEP0, EMEP0, ICEP0, IIEP0, IMEP0


class Sim:
    """The two hooks ChainDma takes over (rd / wr) and a cycle counter."""

    def __init__(self):
        self.dm, self.cycles = {}, 0

    def rd(self, a):
        return self.dm.get(a & 0xFFFFFFFF, 0)

    def wr(self, a, v):
        self.dm[a & 0xFFFFFFFF] = v


def started(n=100, **kw):
    """A standard (unchained) DMA of n words, external -> internal, running."""
    sim = Sim()
    d = ChainDma(sim, **kw)
    for reg, v in ((IIEP0, 0x90000), (IMEP0, 1), (ICEP0, n), (EIEP0, 0x400000), (EMEP0, 1)):
        sim.wr(reg, v)
    sim.wr(DMAC0, DEN)
    assert d.active
    return sim, d


def test_default_costs_nothing():
    sim, d = started()
    for _ in range(50):
        sim.rd(DMAC0)
    assert sim.cycles == 0 and d.active


def test_read_cost_while_active():
    sim, d = started(read_cost=11.6)
    sim.rd(DMAC0)
    assert sim.cycles == 11
    sim.rd(DMAC0)
    sim.rd(DMAC0)
    assert sim.cycles == 34                       # floor(3 x 11.6): the fraction is carried, the count stays an int
    for _ in range(7):
        sim.rd(DMAC0)
    assert sim.cycles == 116 and isinstance(sim.cycles, int)


def test_other_reads_and_idle_cost_nothing():
    sim, d = started(read_cost=11.6)
    for a in (ECEP0, IIEP0, 0x90000, 0x400000):
        sim.rd(a)
    assert sim.cycles == 0
    sim.cycles = 10 ** 6                          # long past the transfer's end
    assert not sim.rd(DMAC0) & DMAS and not d.active
    sim.rd(DMAC0)
    assert sim.cycles == 10 ** 6


def test_poll_count_scales_with_the_cost():
    """A status poll that only reads DMAC0: the transfer's time is the model's, so the reads it takes fall with the
    cost (20 + 100 x 2.1 = 230 cycles: 18 busy reads at 12 / 13 cycles each, the read's 11 / 12 + the loop's 1)."""
    def polls(**kw):
        sim, d = started(**kw)
        n = 0
        while sim.rd(DMAC0) & DMAS:
            n += 1
            sim.cycles += 1                       # the loop's own instruction
            assert n < 1000
        return n, sim.cycles
    n0, _ = polls()
    n1, c1 = polls(read_cost=11.6)
    assert n0 == 230 and n1 == 18 and 230 <= c1 < 230 + 13


def test_default_signature():
    import inspect
    p = inspect.signature(nam_multi.ChainDma.__init__).parameters
    assert p["read_cost"].default == 0
