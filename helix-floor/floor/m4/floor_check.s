@ floor_check.s: the PC asks for the CRC-32 of a range of SDRAM instead of reading the range back, uploaded at run time
@ (auto/floor_check.py), nothing installed. It never writes to the card, and to RAM only its own data (fc_run, fc_arm)
@ or what the firmware's sector read brings (fc_read).
@
@ It answers editor command 0x1d, free in stock, through the command table (0x281c927c, 20 B a command: the dispatcher
@ 0x280ee2a8 calls the word at +4 (stream, context), then the one at +8; a zero at +4 is the stock error reply -45, and
@ so is this command after a restart). fc_arm fills the entry, and only when the stock code this uses is as expected
@ and the entry is free or already ours; the PC calls it once a window has shown the whole module as sent.
@
@ Request: a 32-byte string param (msgpack str or bin, 8 or 16), eight little-endian words:
@   "HXFC", nonce, address, length (0 .. 0x8000), the CRC-32 so far (0 to begin), the CRC-32 of this module, 0,
@   the CRC-32 of the seven words before
@ Reply: bin8, 216 bytes: "HXFC", nonce, the CRC-32 (zlib's, chained), the module's own CRC-32 as it is now, the 196
@   bytes at 0x29f02000 (floor_emmc.py's two stubs and result words), the CRC-32 of all that.
@ Refused with a stock error reply: -201 not such a request, -202 the module is not the one the PC sent, -203 a range
@   outside SDRAM or longer than 0x8000.
@
@ It runs in the editor's task, with no lock held and no RTOS call; the longest range keeps that task about as long as
@ a few card sectors do, and the next request lets the others run.
.syntax unified
.thumb
.text

.equ LEN_MAX, 0x8000
.equ SDRAM, 0x28000000
.equ SDRAM_END, 0x2a000000
.equ SLOTS, 0x29f02000
.equ SLOT_WORDS, 49
.equ OUT_BYTES, 16 + 4 * SLOT_WORDS + 4
.equ STOCK_N, 4                    @ the entries of `stock`
.equ TABLE_AT, 0x400                @ in the module: the CRC table (256 words, host-filled) ends it at 0x800
.equ MODULE, 0x800                  @ the bytes the module's own CRC is of; the data after it is not
.equ REQ, MODULE + 0x20             @ the request's copy
.equ OUT, MODULE + 0x44             @ the reply (its two msgpack bytes in front)

base:
.thumb_func
fc_run:                             @ r0 the editor's stream, r1 {buffer, length, offset of the params, u16 seq}
    push {r4-r8, lr}
    sub sp, #8
    mov r6, r0
    mov r7, r1
    adr.w r8, base
    ldr r0, [r1]
    ldr r2, [r1, #4]
    ldr r3, [r1, #8]
    cmp r3, r2
    bhs bad
    subs r2, r2, r3                 @ the bytes from the param on
    add r0, r3
    ldrb r3, [r0], #1
    cmp r3, #0xda                   @ str16, bin16: two bytes of length; str8, bin8: one
    it ne
    cmpne r3, #0xc5
    bne 1f
    cmp r2, #35
    blo bad
    ldrb r3, [r0], #1
    cmp r3, #0
    bne bad
    b 2f
1:  cmp r3, #0xd9
    it ne
    cmpne r3, #0xc4
    bne bad
    cmp r2, #34
    blo bad
2:  ldrb r3, [r0], #1
    cmp r3, #32
    bne bad
    add r4, r8, #REQ
    movs r2, #0
1:  ldrb r3, [r0, r2]               @ (the request lies unaligned)
    strb r3, [r4, r2]
    adds r2, #1
    cmp r2, #32
    blo 1b
    mov r0, r4
    movs r1, #28
    movs r2, #0
    bl crc
    ldr r1, [r4, #28]
    cmp r0, r1
    bne bad
    ldr r0, [r4]
    ldr r1, magic
    cmp r0, r1
    bne bad
    mov r0, r8                      @ the module as it is now
    mov r1, #MODULE
    movs r2, #0
    bl crc
    ldr r1, [r4, #20]
    cmp r0, r1
    bne other
    mov r5, r0
    ldrd r0, r1, [r4, #8]
    cmp r0, #SDRAM
    blo range
    cmp r0, #SDRAM_END
    bhi range
    cmp r1, #LEN_MAX
    bhi range
    add r2, r0, r1
    cmp r2, #SDRAM_END
    bhi range
    ldr r2, [r4, #16]
    bl crc
    mov r2, r0                      @ the reply
    addw r3, r8, #OUT
    ldr r0, magic
    ldr r1, [r4, #4]
    stm r3!, {r0, r1, r2, r5}
    ldr r1, slots
    movs r2, #SLOT_WORDS
2:  ldr r0, [r1], #4
    str r0, [r3], #4
    subs r2, #1
    bne 2b
    mov r4, r3
    addw r0, r8, #OUT
    movs r1, #OUT_BYTES - 4
    bl crc                          @ (r2 is 0)
    str r0, [r4]
    addw r3, r8, #OUT - 2
    movw r0, #0xc4 | OUT_BYTES << 8
    strh r0, [r3]
    movs r0, #OUT_BYTES + 2
    str r0, [sp]                    @ 0x280ed960(stream, seq, 0, result, length)
    movs r2, #0
    ldrh r1, [r7, #0xc]
    mov r0, r6
    ldr r12, reply
    blx r12
    movs r0, #0
    b out
bad:
    mvn r0, #200
    b out
other:
    mvn r0, #201
    b out
range:
    mvn r0, #202
out:
    add sp, #8
    pop {r4-r8, pc}

@ crc(r0 bytes, r1 how many, r2 the CRC so far) -> r0. Bytes to a word boundary, then words (one load of the data and
@ four of the table each), then the bytes left. Keeps r4 and up.
.thumb_func
crc:
    push {r4, lr}
    adr.w r4, base + TABLE_AT
    mvns r2, r2
1:  cbz r1, 4f
    tst r0, #3
    beq 2f
    bl one
    b 1b
2:  subs r1, #4
    blo 3f
    ldr r3, [r0], #4
    eors r2, r3
.rept 4
    uxtb r3, r2
    ldr r3, [r4, r3, lsl #2]
    eor r2, r3, r2, lsr #8
.endr
    b 2b
3:  adds r1, #4
    beq 4f
    bl one
    subs r1, #4                     @ (below 4 left: comes back here until none is)
    b 3b
4:  mvns r0, r2
    pop {r4, pc}
one:                                @ one byte
    ldrb r3, [r0], #1
    eors r3, r2
    uxtb r3, r3
    ldr r3, [r4, r3, lsl #2]
    eor r2, r3, r2, lsr #8
    subs r1, #1
    bx lr

@ fc_arm(): the verdict in its data's first word: 1 the command answers, -1 stock code is not as expected, -2 the
@ command is another's. The entry as it was goes after it.
.balign 4
.global fc_arm
.thumb_func
fc_arm:
    push {r4-r7, lr}
    sub sp, #4
    adr.w r7, base
    add r4, r7, #(stock - base)
    movs r5, #STOCK_N
1:  ldrd r0, r1, [r4], #8
    ldr r6, [r4], #4
    movs r2, #0
    bl crc
    cmp r0, r6
    bne no_stock
    subs r5, #1
    bne 1b
    ldr r4, entry
    ldm r4, {r0-r3}
    add r5, r7, #MODULE + 4
    stm r5, {r0-r3}
    ldr r5, no_params
    orr r6, r7, #1
    cbnz r3, in_use
    orrs r3, r1, r2
    beq 2f                          @ free
    cmp r1, r5
    bne in_use
    cmp r2, r6
    bne in_use
2:  movs r0, #0x1d
    strb r0, [r4]
    str r6, [r4, #8]
    str r5, [r4, #4]                @ (last: this is what makes the dispatcher take the command)
    movs r0, #1
    b verdict
no_stock:
    mvn r0, #0
    b verdict
in_use:
    mvn r0, #1
verdict:
    str r0, [r7, #MODULE]
    add sp, #4
    pop {r4-r7, pc}

@ fc_read(r0 = group): sectors from the card, 32 entries {buffer, sector, count} of the list at LIST from entry
@ 32 * group on, or up to one with count 0. The word RESULT (0 before the first group) counts the groups read; the
@ card's error stays in it, and nothing is read after that. The PC has the list and that word checked by fc_run.
.global fc_read
.thumb_func
fc_read:
    push {r4-r6, lr}
    ldr r6, result
    ldr r1, [r6]
    cmp r1, #0
    blt 3f
    add r0, r0, r0, lsl #1
    ldr r4, list
    add r4, r4, r0, lsl #7
    movs r5, #32
1:  ldm r4!, {r0-r2}
    cbz r2, 2f
    ldr r3, read
    blx r3
    cmp r0, #0
    blt 4f
    subs r5, #1
    bne 1b
2:  ldr r0, [r6]
    adds r0, #1
4:  str r0, [r6]
3:  pop {r4-r6, pc}

.balign 4
result:     .word SLOTS + 0x40
list:       .word 0x29f20000
read:       .word 0x1000504d
magic:      .ascii "HXFC"
slots:      .word SLOTS
reply:      .word 0x280ed961
no_params:  .word 0x280f77fd        @ the check of commands without parameters (movs r0, #0; bx lr)
entry:      .word 0x281c927c + 20 * 0x1d
stock:                              @ {address, bytes, CRC-32 (host-filled)} of the stock code used
    .word 0x280ed964, 0x15c, 0      @ the reply (without its first instruction, which the bridge port replaces)
    .word 0x280ee2a8, 0x2e4, 0      @ the dispatcher
    .word 0x280f77fc, 4, 0          @ the check of commands without parameters
    .word 0x1000504c, 0x30, 0       @ the sector read's beginning
