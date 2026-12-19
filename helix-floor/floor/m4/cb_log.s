@ cb_log.s: a RAM trial's logger (auto/cb_log_live.py; never in a build). Two groups of hooks, each switchable:
@
@ notify: the stock's change notifiers (0x2813b488..0x2813bf30) build a message on their own stack and call one of ten
@ callback words, engine + 0x42b0 + 4 k (k 0..9), with r0 = the message. The trial points word k at thunk k (cb_thunks),
@ which counts the call (cb_calls[k]), skips the codes in cb_skip (the level meters: counted in cb_skipped, not logged),
@ logs the rest when bit k of cb_mask is set (five records: T40..T44, cb_offs) and goes on to the original callback
@ (cb_orig[k]) with r0-r3, sp and lr as the notifier left them.
@
@ store: up to 32 stock functions (st_entry: the store object's API at engine + 0x505c, 0x28120ea4 among them) get a
@ b.w in their first word to thunk k (st_thunks, 24 B each), which counts the call (st_calls[k]), logs it when bit k of
@ st_mask is set (three records T50..T52: r0 r1 r2 / r3 and the caller's stack words 0 1 / 2 3 and the return address)
@ and then runs the function's first four bytes (copied into the thunk; cb_log_live.py takes only sites whose first
@ four bytes are whole instructions that use neither pc nor a branch) and goes on at the function + 4. A logged site
@ with st_dump[k] = n also logs the 48 B its r(n - 1) points at (four records T58..T5B), when that is an aligned SRAM /
@ SDRAM address.
@
@ The ring at the module + RING: header {'CBLG', count, 0, 0}, then N records of 16 B, record i at RING + 16 +
@ 16 (i mod N), word 0 = i << 16 | k << 8 | kind + j. Interrupts are off while a thunk counts and logs (PRIMASK kept).

    .syntax unified
    .thumb
    .text

.equ RING, 0x640
.equ N, 155                         @ (4096 - RING - 16) / 16
.equ MAGIC, 0x474c4243              @ 'CBLG'
.equ NSKIP, 4
.equ NSITE, 32

    .p2align 2
cb_thunks:
    .irp k, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9
    push {r0-r4, lr}
    movs r4, #\k
    b.n cb_common
    nop
    .endr

    .p2align 2
st_thunks:                          @ 24 B each: the first four bytes at +12 and the function + 4 | 1 at +20 are
    .irp k, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31
    push {r0-r4, lr}                @ written by cb_log_live.py
    movs r4, #\k
    bl st_common
    pop.w {r0-r4, lr}
    .word 0xbf00bf00
    ldr.w pc, [pc, #0]
    .word 0
    .endr

    .thumb_func
cb_common:                          @ r4 the word's k; r0 the message; r0-r4, lr on the stack
    push {r5-r7, lr}
    mrs r5, primask
    cpsid i
    adr r2, cb_calls
    ldr r3, [r2, r4, lsl #2]
    adds r3, #1
    str r3, [r2, r4, lsl #2]
    adr r2, cb_mask
    ldr r2, [r2]
    lsrs r2, r4
    lsls r2, r2, #31
    beq 9f
    ldrh r2, [r0, #4]               @ the message's code
    adr r3, cb_skip
    movs r6, #0
2:  ldrh r7, [r3, r6, lsl #1]
    cmp r7, r2
    beq 3f
    adds r6, #1
    cmp r6, #NSKIP
    blo 2b
    adr r1, cb_offs
    lsls r2, r4, #8
    adds r2, #0x40
    movs r3, #5
    bl put
    b 9f
3:  adr r3, cb_skipped
    ldr r7, [r3, r6, lsl #2]
    adds r7, #1
    str r7, [r3, r6, lsl #2]
9:  msr primask, r5
    adr r2, cb_orig
    ldr r12, [r2, r4, lsl #2]
    pop {r5-r7, lr}
    pop {r0-r4, lr}
    bx r12

    .thumb_func
st_common:                          @ r4 the site's k; the thunk's r0-r4, lr on the stack, then the caller's stack
    push {r5-r7, lr}
    mrs r5, primask
    cpsid i
    adr r2, st_calls
    ldr r3, [r2, r4, lsl #2]
    adds r3, #1
    str r3, [r2, r4, lsl #2]
    adr r2, st_mask
    ldr r2, [r2]
    lsrs r2, r4
    lsls r2, r2, #31
    beq 9f
    mov r0, sp
    adr r1, st_offs
    lsls r2, r4, #8
    adds r2, #0x50
    movs r3, #3
    bl put
    adr r2, st_dump                 @ st_dump[k] = n (1..4): also log 48 B at r(n - 1), when it is a word-aligned
    ldrb r2, [r2, r4]               @ address in SRAM (0x20000000..0x20070000) or SDRAM (0x28000000..0x29f00000)
    cbz r2, 9f
    add r0, sp, #12                 @ the thunk's r0 at sp + 16
    ldr r0, [r0, r2, lsl #2]
    tst r0, #3
    bne 9f
    sub r1, r0, #0x20000000
    cmp r1, #0x70000
    blo 1f
    sub r1, r0, #0x28000000
    cmp r1, #0x1f00000
    bhs 9f
1:  adr r1, dump_offs
    lsls r2, r4, #8
    adds r2, #0x58
    movs r3, #4
    bl put
9:  msr primask, r5
    pop {r5-r7, pc}

    .thumb_func
put:                                @ r0 a base, r1 its offsets (3 a record), r2 k << 8 | kind, r3 records
    push {r4-r7, lr}
    adr r4, cb_thunks
    add r4, r4, #RING
    ldr r5, =MAGIC
    str r5, [r4]
    ldr r5, [r4, #4]
    movs r6, #0
1:  movw r12, #N
    udiv r7, r5, r12
    mls r7, r7, r12, r5
    add r7, r4, r7, lsl #4
    adds r7, #16
    lsls r12, r5, #16
    orr r12, r12, r2
    add r12, r12, r6
    str r12, [r7]
    add lr, r1, r6, lsl #1
    add lr, lr, r6
    ldrb r12, [lr]
    ldr r12, [r0, r12]
    str r12, [r7, #4]
    ldrb r12, [lr, #1]
    ldr r12, [r0, r12]
    str r12, [r7, #8]
    ldrb r12, [lr, #2]
    ldr r12, [r0, r12]
    str r12, [r7, #12]
    adds r5, #1
    adds r6, #1
    cmp r6, r3
    blo 1b
    str r5, [r4, #4]
    pop {r4-r7, pc}

    .ltorg
    .p2align 2
cb_orig:                            @ the ten callback words as they were (written before `on`)
    .space 40
cb_mask:                            @ bit k: log word k's calls
    .word 0x3ff
cb_calls:
    .space 40
cb_skipped:                         @ the calls of cb_skip's codes (not logged)
    .space 4 * NSKIP
cb_skip:                            @ codes not logged (0xffff: none): the level meters
    .hword 0x280c, 0x290c, 0x2b0e, 0xffff
st_mask:                            @ bit k: log site k's calls (all are counted)
    .word 0
st_calls:
    .space 4 * NSITE
st_entry:                           @ the sites (cb_log_live.py writes them; 0: none)
    .space 4 * NSITE
cb_offs:                            @ from the message: +4 (its code) .. +36, then the notifier's frame +0xb0 .. +0xc0
    .byte 4, 8, 12, 16, 20, 24, 28, 32, 36, 0xb0, 0xb4, 0xb8, 0xbc, 0xc0, 0
st_offs:                            @ from st_common's sp: r0 r1 r2, r3 and the caller's [sp] [sp+4], [sp+8] [sp+12], lr
    .byte 16, 20, 24, 28, 40, 44, 48, 52, 36
dump_offs:                          @ a dump: the 48 B at the register (four records T58..T5B)
    .byte 0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44
st_dump:                            @ per site: 0, or n: dump at r(n - 1) (cb_log_live.py writes it)
    .space NSITE
    .p2align 2
cb_end:
