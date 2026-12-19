@ cb_log.s: a RAM trial's logger of the engine's change notifiers (auto/cb_log_live.py; never in a build).
@
@ The stock's change notifiers (0x2813b488..0x2813bf30: a value 0x1406, a controller, a snapshot ... change) each build
@ a message on their own stack and call one of ten callback words, engine + 0x42b0 + 4 k (k 0..9), with r0 = the
@ message (mov r0, sp; blx r4). The trial points callback word k at thunk k here, which logs the call and goes on to
@ the word's original callback (cb_orig[k]) with r0-r3, sp and lr as the notifier left them: the call goes on as before.
@
@ Per call (when bit k of cb_mask is set): cb_calls[k] + 1, and five records in the ring at the module + RING:
@ header {'CBLG', count, 0, 0}, then N records of 16 B, record i at RING + 16 + 16 (i mod N):
@   word 0 = i << 16 | k << 8 | 0x40 + j, then three words read from the message: j 0: +4 +8 +12 (+4: the code in
@   its low half), j 1: +16 +20 +24, j 2: +28 +32 +36, j 3: +0xb0 +0xb4 +0xb8, j 4: +0xbc +0xc0 +0 (j 3 / 4: the
@   notifier's own stack frame above the message, where its return address is: 0xb0..0xc0 by its push and sub).
@ Interrupts are off while it writes (PRIMASK saved and put back).
@
@ Layout (cb_log_live.py checks it): the thunks at 0 (8 B each), cb_orig, cb_mask, cb_calls, the offsets, all under
@ RING (0x200); the ring to the end of the trial's 4 KB.

    .syntax unified
    .thumb
    .text

.equ RING, 0x200
.equ N, 223                         @ (4096 - RING - 16) / 16
.equ MAGIC, 0x474c4243              @ 'CBLG'

    .p2align 2
cb_thunks:
    .irp k, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9
    push {r0-r4, lr}
    movs r4, #\k
    b.n cb_common
    nop
    .endr

    .thumb_func
cb_common:                          @ r4 the word's k; r0 the message; r0-r4, lr on the stack
    push {r5-r7}
    mrs r1, primask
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
    adr r5, cb_thunks
    add r5, r5, #RING
    ldr r6, =MAGIC
    str r6, [r5]
    ldr r6, [r5, #4]                @ the count
    movs r3, #0                     @ j
1:  movw r12, #N
    udiv r2, r6, r12
    mls r2, r2, r12, r6
    add r2, r5, r2, lsl #4
    adds r2, #16                    @ the record
    lsls r7, r6, #16
    orr r7, r7, r4, lsl #8
    add r7, r7, r3
    adds r7, #0x40
    str r7, [r2]
    adr r7, cb_offs
    add r7, r7, r3, lsl #1
    add r7, r7, r3                  @ cb_offs + 3 j
    ldrb lr, [r7]
    ldr lr, [r0, lr]
    str lr, [r2, #4]
    ldrb lr, [r7, #1]
    ldr lr, [r0, lr]
    str lr, [r2, #8]
    ldrb lr, [r7, #2]
    ldr lr, [r0, lr]
    str lr, [r2, #12]
    adds r6, #1
    adds r3, #1
    cmp r3, #5
    blo 1b
    str r6, [r5, #4]
9:  msr primask, r1
    adr r2, cb_orig
    ldr r12, [r2, r4, lsl #2]
    pop {r5-r7}
    pop {r0-r4, lr}
    bx r12

    .ltorg
    .p2align 2
cb_orig:                            @ the ten callback words as they were (cb_log_live.py writes them before `on`)
    .space 40
cb_mask:                            @ bit k: log word k's calls (cb_calls counts them all)
    .word 0x3ff
cb_calls:
    .space 40
cb_offs:
    .byte 4, 8, 12, 16, 20, 24, 28, 32, 36, 0xb0, 0xb4, 0xb8, 0xbc, 0xc0, 0
    .p2align 2
cb_end:
