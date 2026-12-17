@ amp_list.s: the NAM amp list (env NAM_AMP_LIST=1, amp_list.py). Position independent; the build writes al_data.
@
@ The Amp > NAM folder (list (12, 2)) gets one entry per store number that holds a healthy Lite or Pedal capture, in
@ number order, named as the capture, then the block types as they are today. Picking an entry inserts its block and
@ sets the Model (parameter 0) to the entry's store number.
@
@ al_init: the boot stub's last init word names it (it was afb_init / nc_init): it registers al_tick as a UI tick
@   listener (class 3, the UI scan task, about every 10 ms), then calls the init it replaced.
@ al_tick: until the list is written (al_state 0), after APP_STARTED, calls al_fill: 1 written or nothing to write,
@   2 the folder is not the build's (left alone), 0 not now (tries again next tick).
@ al_fill: only with the store's state block valid (FN6C), its name cache complete (TREADY 1), the home view shown and
@   the model list hidden, and the folder's words as the build left them (its pointer the build's array, its count
@   the visible block types). Reads the name cache lock-free (word, name, word again: a change means not now), copies
@   the anchor item of the capture's kind and layer class into ITEMS (A2 Lite, Lite 16, Lite 14, Pedal: Full, empty,
@   damaged and unread numbers get none), writes the name (cut to the item's 25 characters) and the store number at
@   +0x29 with the tag at +0x2a / +0x2b (the firmware writes only +0x28 and the word +0x2c). Then the visible block
@   types (copies of the build's own items), the pointer word, and the count word last. With no capture: nothing.
@   The build's own items (the boot scan's anchors) are never written.
@ al_assign: the assign stub's word (0x28148a88) names it. Called from one of the browser's three model choices
@   (the return addresses AL_RET1..3) with a key (+0xc category 12, +0xd sub 2, +0x10 index) on one of our tagged
@   entries: the stock assignment body with r3 = 0, then the Model is set to the entry's number as a knob turn
@   (CORE_ADJUST, delta number - current, accel 0). Every other call goes to the stub's old target as it came.
@ al_pic_r4 / al_pic_r3: Look A's far part calls stored_picture(id, &side) from its model grid (item in r4) and from
@   picture_of_name (item in r3). For one of our tagged entries, the capture table's picture of its number
@   (ICONS + 1920, u16 per number - 1, 0xffff none) when the icon store has one; else stored_picture as before.
.syntax unified
.thumb

.equ SB, 0x29FC0000                 @ the store's state block (nam_store.SB)
.equ MAGIC, 0x43364E46              @ "FN6C"
.equ TREADY, 0x5C                   @ 1: the name cache holds every number
.equ TITLE, 0x29FF6000              @ the name cache: 64 B per number 1..128 (nam_store.TITLE)
.equ T_TAG, 0x4E
.equ HOME_VIEW, 0x2818C21C          @ 1 while the home view is shown
.equ MODELS_NODE, 0x28175358        @ the model list's layer node: bit 0 shown
.equ FOLDER_PTR, 0x281342E8         @ list (12, 2)'s pointer word (0x28134220 + 4 x 50)
.equ CNT_OFF, 0x130                 @ its count word, 0x28134418
.equ APP_STARTED, 0x28185321        @ byte: set after the boot preset load
.equ UI_ADD, 0x2808C1E5             @ ui_addListenerNamed(listener, name)
.equ BODY, 0x28148909               @ the assignment body (ctx, block, key, r3)
.equ GET_PARAM, 0x2813AAB9          @ (ctx, block, query, out): out byte 0 the type, bytes 1..4 the value
.equ CORE_ADJUST, 0x2814B135        @ (ctx, block, query, delta; [sp] accel): a knob turn
.equ AL_RET1, 0x280CA499            @ the browser's three calls of the stub (their return addresses)
.equ AL_RET2, 0x280CAAB3
.equ AL_RET3, 0x280CAB8F
.equ ICONS, 0x29A00000              @ the block picture store ("HXPI")
.equ HXPI, 0x49505848
.equ MAXN, 128                      @ entries in the folder, at most
.equ ISIZE, 48
.equ TAG0, 0xA1                     @ an entry of ours: +0x2a, +0x2b
.equ TAG1, 0x5E
.equ ROOM, 25                       @ the item's name room (+0xe, 26 bytes with the NUL)
.equ CUTMIN, 12                     @ a long name is cut at its last space at or after this
.equ D_ITEMS, 0                     @ al_data's words
.equ D_ANCHOR, 4
.equ D_NTYPES, 8
.equ D_OLDINIT, 12
.equ D_OLDASSIGN, 16
.equ D_SPIC, 20
.equ D_ANC, 24                      @ 4 words: the anchors of Lite class 0, 1, 2 and of the Pedal
.equ D_STATE, 40
.equ D_COUNT, 44
.equ D_LSN, 48                      @ the listener (0x1c bytes)

    .text
    .align 2
al_init:                            @ () -> 0
    push {r4, lr}
    adr.w r4, al_data
    movs r0, #0
    str r0, [r4, #D_STATE]
    add r1, r4, #D_LSN
    movs r2, #7
1:  str r0, [r1], #4
    subs r2, #1
    bne 1b
    add r0, r4, #D_LSN
    adr.w r1, al_tick
    orr r1, r1, #1
    str r1, [r0, #8]                @ the handler
    movs r1, #3
    strb r1, [r0, #0x10]            @ class 3: the UI tick
    adr.w r1, al_lname
    ldr r3, =UI_ADD
    blx r3
    ldr r3, [r4, #D_OLDINIT]        @ the init this word named before
    cbz r3, 2f
    blx r3
2:  movs r0, #0
    pop {r4, pc}

al_tick:                            @ (event, ctx)
    push {r4, lr}
    adr.w r4, al_data
    ldr r0, [r4, #D_STATE]
    cbnz r0, 1f
    ldr r0, =APP_STARTED
    ldrb r0, [r0]
    cbz r0, 1f
    bl al_fill
    str r0, [r4, #D_STATE]
1:  pop {r4, pc}

@ al_fill() -> r0: 0 not now, 1 written (or no capture: nothing written), 2 the folder is not the build's
al_fill:
    push {r4-r11, lr}
    sub sp, #68                     @ the name (64 B)
    adr.w r8, al_data
    ldr r0, =SB
    ldr r1, [r0]
    ldr r2, =MAGIC
    cmp r1, r2
    bne f_not
    ldr r1, [r0, #TREADY]
    cmp r1, #1
    bne f_not
    ldr r0, =HOME_VIEW
    ldr r0, [r0]
    cmp r0, #1
    bne f_not
    ldr r0, =MODELS_NODE
    ldr r0, [r0]
    tst r0, #1
    bne f_not
    ldr r0, =FOLDER_PTR
    ldr r1, [r0]
    ldr r2, [r8, #D_ANCHOR]
    cmp r1, r2
    bne f_off
    ldr r1, [r0, #CNT_OFF]
    ldr r2, [r8, #D_NTYPES]
    cmp r1, r2
    bne f_off
    ldr r7, [r8, #D_ITEMS]
    movs r6, #0                     @ entries written
    movs r4, #1                     @ the store number
    ldr r5, =TITLE
f_loop:
    ldr r9, [r5]
    lsrs r0, r9, #24
    cmp r0, #T_TAG
    bne f_not                       @ not read yet (the cache is being refreshed): not now
    and r0, r9, #3
    cmp r0, #1
    beq f_ok
    cmp r0, #3
    bne f_next                      @ empty, damaged, ...
f_ok:
    ubfx r0, r9, #2, #2             @ kind - 1: 0 Full, 1 Lite, 2 Pedal
    ubfx r1, r9, #4, #2             @ the layer class: 0, 1 (16), 2 (14)
    cmp r0, #1
    bne 1f
    cmp r1, #3
    beq f_next
    add r1, r8, r1, lsl #2
    ldr r10, [r1, #D_ANC]           @ the Lite anchor of this class
    b 2f
1:  cmp r0, #2
    bne f_next                      @ a Full, or another kind
    cmp r1, #0
    bne f_next
    ldr r10, [r8, #(D_ANC + 12)]    @ the Pedal's
2:  cmp r10, #0
    beq f_next
    ldr r0, [r8, #D_NTYPES]
    rsb r0, r0, #MAXN
    cmp r6, r0
    bhs f_full                      @ room for the block types after the entries
    add r11, r6, r6, lsl #1
    add r11, r7, r11, lsl #4        @ the entry
    movs r2, #0
3:  ldr r0, [r10, r2]
    str r0, [r11, r2]
    adds r2, #4
    cmp r2, #ISIZE
    blo 3b
    and r0, r9, #3
    cmp r0, #3
    beq f_noname
    add r1, r5, #4                  @ the name, to the stack (printable bytes; others '?')
    movs r2, #0
4:  ldrb r0, [r1, r2]
    cbz r0, 6f
    cmp r0, #0x20
    blo 5f
    cmp r0, #0x7F
    blo 7f
5:  movs r0, #0x3F
7:  strb r0, [sp, r2]
    adds r2, #1
    cmp r2, #59
    blo 4b
6:  movs r0, #0
    strb r0, [sp, r2]
    dmb sy
    ldr r0, [r5]                    @ the word again: unchanged, or not now
    cmp r0, r9
    bne f_not
    cbnz r2, f_cut
f_noname:                           @ "Capture <n>"
    adr.w r1, al_cap
    movs r2, #0
1:  ldrb r0, [r1, r2]
    strb r0, [sp, r2]
    adds r2, #1
    cmp r2, #8
    blo 1b
    mov r0, r4
    cmp r0, #100
    blo 2f
    movs r1, #100
    udiv r3, r0, r1
    mls r0, r3, r1, r0
    adds r3, #0x30
    strb r3, [sp, r2]
    adds r2, #1
    b 3f
2:  cmp r0, #10
    blo 4f
3:  movs r1, #10
    udiv r3, r0, r1
    mls r0, r3, r1, r0
    adds r3, #0x30
    strb r3, [sp, r2]
    adds r2, #1
4:  adds r0, #0x30
    strb r0, [sp, r2]
    adds r2, #1
f_cut:                              @ r2 the name's length: cut to ROOM
    cmp r2, #ROOM
    bls f_put
    movs r2, #ROOM
    ldrb r0, [sp, #ROOM]
    cmp r0, #0x20
    beq 2f                          @ a word ends at the room
    movs r1, #(ROOM - 1)
1:  ldrb r0, [sp, r1]
    cmp r0, #0x20
    beq 3f
    subs r1, #1
    cmp r1, #CUTMIN
    bhs 1b
    b 2f
3:  mov r2, r1                      @ at the last space
2:  cmp r2, #1                      @ no spaces, dashes, ... at the end of a cut
    bls f_put
    subs r1, r2, #1
    ldrb r0, [sp, r1]
    adr.w r3, al_trim
4:  ldrb r12, [r3], #1
    cmp r12, #0
    beq f_put
    cmp r12, r0
    bne 4b
    mov r2, r1
    b 2b
f_put:
    movs r1, #0                     @ the name at +0xe, NUL padded to 26
1:  movs r0, #0
    cmp r1, r2
    it lo
    ldrblo r0, [sp, r1]
    add r3, r11, r1
    strb r0, [r3, #0xe]
    adds r1, #1
    cmp r1, #(ROOM + 1)
    blo 1b
    strb r4, [r11, #0x29]           @ the store number
    movs r0, #TAG0
    strb r0, [r11, #0x2a]
    movs r0, #TAG1
    strb r0, [r11, #0x2b]
    adds r6, #1
f_next:
    adds r4, #1
    adds r5, #64
    cmp r4, #(MAXN + 1)
    blo f_loop
f_full:
    movs r0, #1
    cbz r6, f_ret                   @ no capture: the folder as it is
    ldr r10, [r8, #D_ANCHOR]        @ then the block types (the build's visible items, copied)
    ldr r9, [r8, #D_NTYPES]
    add r11, r6, r6, lsl #1
    add r11, r7, r11, lsl #4
    movs r0, #ISIZE
    mul r9, r9, r0
    movs r2, #0
1:  ldr r0, [r10, r2]
    str r0, [r11, r2]
    adds r2, #4
    cmp r2, r9
    blo 1b
    ldr r0, [r8, #D_NTYPES]
    add r6, r6, r0
    ldr r1, =FOLDER_PTR
    dmb sy
    str r7, [r1]                    @ the pointer, then the count (each reader of the old count finds whole items)
    dmb sy
    str r6, [r1, #CNT_OFF]
    dmb sy
    str r6, [r8, #D_COUNT]
    movs r0, #1
f_ret:
    add sp, #68
    pop {r4-r11, pc}
f_not:
    movs r0, #0
    b f_ret
f_off:
    movs r0, #2
    b f_ret

al_assign:                          @ (ctx, block, key, r3), lr the caller's
    push {r4, r5, r6, r7, r8, lr}
    sub sp, #40                     @ [sp] accel; sp+8 the query (12 B); sp+20 get_param's out (12 B)
    mov r5, r0
    mov r6, r1
    mov r7, r2
    mov r8, r3
    movs r4, #0                     @ the entry's store number (0: not ours)
    ldr r0, =AL_RET1
    cmp lr, r0
    beq 1f
    ldr r0, =AL_RET2
    cmp lr, r0
    beq 1f
    ldr r0, =AL_RET3
    cmp lr, r0
    bne a_go
1:  ldrb r0, [r7, #0xc]
    cmp r0, #12
    bne a_go
    ldrb r0, [r7, #0xd]
    cmp r0, #2
    bne a_go
    ldr r2, [r7, #0x10]             @ the index
    ldr r12, =FOLDER_PTR
    ldr r0, [r12]
    adr.w r1, al_data
    ldr r1, [r1, #D_ITEMS]
    cmp r0, r1
    bne a_go
    ldr r0, [r12, #CNT_OFF]
    cmp r2, r0
    bhs a_go
    add r2, r2, r2, lsl #1
    add r2, r1, r2, lsl #4
    ldrb r0, [r2, #0x2a]
    cmp r0, #TAG0
    bne a_go
    ldrb r0, [r2, #0x2b]
    cmp r0, #TAG1
    bne a_go
    ldrb r4, [r2, #0x29]
a_go:
    mov r0, r5
    mov r1, r6
    mov r2, r7
    cbz r4, 2f
    movs r3, #0                     @ ours: the body, as the stub calls it (no settle: the Model is set below)
    ldr r12, =BODY
    b 3f
2:  mov r3, r8                      @ not ours: the stub's old target, as it came
    adr.w r12, al_data
    ldr r12, [r12, #D_OLDASSIGN]
3:  blx r12
    mov r7, r0
    cmp r0, #0
    blt a_ret
    cbz r4, a_ret
    mvn r0, #1                      @ the query {-2: the block's model, 0: parameter 0, 0}
    str r0, [sp, #8]
    movs r0, #0
    str r0, [sp, #12]
    str r0, [sp, #16]
    str r0, [sp, #20]
    str r0, [sp, #24]
    mov r0, r5
    mov r1, r6
    add r2, sp, #8
    add r3, sp, #20
    ldr r12, =GET_PARAM
    blx r12
    cmp r0, #0
    blt a_ret
    ldr r1, [sp, #20]               @ the value: bytes 1..4
    lsrs r1, r1, #8
    ldrb r0, [sp, #24]
    orr r1, r1, r0, lsl #24
    subs r3, r4, r1                 @ the turn that lands on the number
    beq a_ret
    movs r0, #0
    str r0, [sp]                    @ accel 0: old + delta, clamped
    mvn r0, #1
    str r0, [sp, #8]
    movs r0, #0
    str r0, [sp, #12]
    str r0, [sp, #16]
    mov r0, r5
    mov r1, r6
    add r2, sp, #8
    ldr r12, =CORE_ADJUST
    blx r12
a_ret:
    mov r0, r7
    add sp, #40
    pop {r4, r5, r6, r7, r8, pc}

al_stock_assign:                    @ the stub's stock bytes, for a build without another hook there
    movs r3, #0
    ldr pc, =BODY

al_pic_r4:                          @ (id, &side), the item in r4: Look A's model grid
    mov r2, r4
    b al_pic
al_pic_r3:                          @ (id, &side), the item in r3: picture_of_name
    mov r2, r3
al_pic:
    push {r4, r5, r6, lr}
    adr.w r12, al_data
    ldr r3, [r12, #D_ITEMS]
    subs r3, r2, r3
    cmp r3, #(MAXN * ISIZE)
    bhs p_stock
    ldrb r3, [r2, #0x2a]
    cmp r3, #TAG0
    bne p_stock
    ldrb r3, [r2, #0x2b]
    cmp r3, #TAG1
    bne p_stock
    ldrb r4, [r2, #0x29]
    subs r4, #1
    cmp r4, #MAXN
    bhs p_stock
    ldr r5, =ICONS
    ldr r3, [r5]
    ldr r6, =HXPI
    cmp r3, r6
    bne p_stock
    ldrh r6, [r5, #4]               @ the side, 1..38
    subs r3, r6, #1
    cmp r3, #38
    bhs p_stock
    ldrh r3, [r5, #1912]            @ the NAM marker: 0, no capture table
    cbz r3, p_stock
    add r3, r5, #1920
    ldrh r3, [r3, r4, lsl #1]       @ the number's picture (0xffff: none)
    ldrh r12, [r5, #12]
    cmp r3, r12
    bhs p_stock
    str r6, [r1]
    ldrh r12, [r5, #14]
    mul r3, r3, r12
    add r0, r5, #5120
    add r0, r0, r3, lsl #9
    pop {r4, r5, r6, pc}
p_stock:
    pop {r4, r5, r6, lr}
    adr.w r12, al_data
    ldr r12, [r12, #D_SPIC]
    bx r12

al_fillnow:                         @ (arg) -> the result: al_fill once, if not written yet (the RAM trial's call)
    push {r4, lr}
    adr.w r4, al_data
    ldr r0, [r4, #D_STATE]
    cbnz r0, 1f
    bl al_fill
    str r0, [r4, #D_STATE]
1:  pop {r4, pc}

    .ltorg
    .align 2
al_lname:
    .asciz "nam_alist"
al_cap:
    .ascii "Capture "
al_trim:
    .asciz " -_,/("
    .align 2
al_data:                            @ the build writes D_ITEMS .. D_ANC + 12; the rest run time
    .space 48 + 0x1c
al_end:
