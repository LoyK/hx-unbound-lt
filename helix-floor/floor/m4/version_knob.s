@ version_knob.s: knob 1 of a NAM block as Lock / Amp / Version (env NAM_VERSION_KNOB=1, version_knob.py).
@
@ On a NAM block, knob 1 on the first page of its parameters (the Model) has up to three states:
@   Amp     the stock Model knob: turn, press-and-turn (snapshot control), hold all stock.
@   Version (NAM A2 Lite / Lite 16 / Lite 14 only) a plain turn changes the block's type to the next version of the
@           same amp (A2 Lite, Lite 16, Lite 14 in that order, stopping at the ends, only versions vk_versions offers),
@           keeping the capture number and the knob values (vk_keep). The label reads "Version", the value text the
@           version's name, the slider (Look A's dial) its place. Press-and-turn is refused; hold stays stock.
@   Locked  a turn and a press-and-turn change nothing; the value text gets the mark (vk_mark) in front. Hold stock.
@ A short press cycles the state. Global Settings > Unbound "Model Knob / Lock" On (default): Locked -> Amp -> Version
@ -> Locked (NAM A2 Full / NAM Pedal: Locked <-> Amp). Off: Amp <-> Version (Full / Pedal: the stock press). On the
@ blocks it takes, the press no longer resets the Model. Every block selection (a preset load's too: the selection
@ store) starts again in Locked (On) or Amp (Off).
@
@ Hooks (version_knob.py checks each against its stock bytes; no branch lands inside a window):
@ vk_key: the knob panel key listener's release table word for code 12 (0x280b0170, stock 0x280b01a3).
@ vk_turn: the first 8 bytes of the knob turn step 0x280ab060 (panel, knob, delta, r3: 1 = press-and-turn).
@ vk_sel: the first 8 bytes of the selection store 0x28105694 (replayed with the bl they cut).
@ vk_text8 / vk_text7: the 8-byte windows 0x280ad368 / 0x280ad4c4 of the knob draw (knob r4's value text).
@ vk_name: the 8-byte window 0x280ad3b4 of the knob draw (mov r0, r4; bl 0x280cd804: knob r4's name, r1 = sl set
@   at 0x280ad3b2; then b 0x280ad37c), word aligned for the jump.
@ vk_assign: the amp list's al_data old-assign word (al_assign's call for every folder entry that is not one of its
@   captures): a NAM A2 Lite / Lite 16 / Lite 14 block-type card from the browser on a block of that family goes
@   through vk_keep; everything else goes on to the old target as it came.
@ Position independent: the build writes vk_on / vk_fld (the setting), vk_anc (the folder's items) and vk_old.
.syntax unified
.thumb

.equ KEY_STOCK, 0x280b01a3          @ the release table's stock target for codes 12..17
.equ KEY_DONE, 0x280b0021           @ the listener's epilogue (add sp, #0x19c; pop)
.equ TURN_REST, 0x280ab069          @ 0x280ab060 after its first 8 bytes
.equ SEL_REST, 0x2810569f           @ 0x28105694 after its first 10 bytes (its bl replayed here)
.equ TEXT_RET, 0x280ad371           @ after the value text's bl (it sets the slider from [sp, #0xb0] next)
.equ NAME_RET, 0x280ad37d           @ where the draw goes after the name (the b at 0x280ad3ba)
.equ PRESET_OBJ, 0x28114a1d         @ the current preset object (ctx)
.equ SEL_BLOCK, 0x281043e9          @ the selected block (r0 -> its path byte)
.equ RESELECT, 0x281043ed           @ (block, path): the joystick's selection after its type change
.equ BLOCK_DESC, 0x28148ccd         @ (ctx, block, out 52 B) -> < 0 none; preset id at +1
.equ REDRAW, 0x280adca9             @ the knob panel's redraw (panel, 1)
.equ VALUE_TEXT, 0x280cde31         @ a knob's value text (knob, text)
.equ NAME_TEXT, 0x280cd805          @ a knob's name (knob, text)
.equ GET_PARAM, 0x2813aab9          @ (ctx, block, query, out): out byte 0 the type, bytes 1..4 the value
.equ ASSIGN1, 0x28148a8d            @ the joystick's model assignment (ctx, block, key)
.equ ITEM_MODEL, 0x28134ed1         @ (an item's word +4, &u16) -> the model a key carries
.equ ENGINE, 0x2813c555             @ (ctx) -> the engine
.equ READY, 0x28137af1              @ () -> 0 when the engine takes no change
.equ CTX_OK, 0x2813c455             @ (ctx) -> 0 when not
.equ RESOLVE, 0x2813e18d            @ (engine, block, query word 0, out 8 B) -> < 0 when the block has no such model
.equ CTX_LOCK, 0x2813e63d           @ (ctx): the stock's lock around a parameter change
.equ CTX_UNLOCK, 0x2813e655
.equ SET_VALUE, 0x2813ba7d          @ (engine, block, query, value record {type, value}): the knob turn's set
.equ CORE_ADJUST, 0x2814b135        @ (ctx, block, query, step; [sp] accel): a knob turn's own path (ir_filter's settle)
.equ ID_OF, 0x2813d05d              @ (engine, resolved, out 0x50 B, &id): a parameter's id in the store (0x2814ad70's)
.equ STORE_SET, 0x28120ea5          @ (engine + 0x505c, id, 0, index; flag, &record, 1): the store's set (0x2814ad70's)
.equ REC_IN, 0x281439b5             @ (outer {type, value at +1}, out): the store's form {u8 type, pad, u32 at +4}
.equ MODEL_MAX, 127                 @ the highest Model number vk_set stores (version slot 128 is never used)
.equ STORE_REST, 0x28120ea9         @ 0x28120ea4 after its first word (its push.w) (vk_logset, trial only)
.equ SEL_WORD, 0x281f2030           @ the selection the store writes: the block (word), its path (byte at +4)
.equ PANEL, 0x28185254              @ the knob panel's state (the listener's r5, the draw's panel)
.equ FOLDER_PTR, 0x281342e8         @ the NAM folder's list pointer (amp_list.s), its count at +0x130
.equ CNT_OFF, 0x130
.equ AL_RET1, 0x280ca499            @ the browser's three calls of the assign stub (their return addresses)
.equ AL_RET2, 0x280caab3
.equ AL_RET3, 0x280cab8f
.equ AL_LR, 116                     @ al_assign's caller's lr in its frame: sub sp, #96 + 5 saved registers
.equ P_SHOWN, 0x00
.equ P_KIND, 0x60                   @ 0: a block's parameters
.equ P_PAGE, 0x62
.equ P_ARM, 0x80                    @ knob k pressed (+k)
.equ P_TURNS, 0x88                  @ turns while pressed (+k)
.equ P_HELD, 0x90                   @ another key held
.equ DESC, 0x34
.equ BUF, 32                        @ the value text's room (the setter takes 0x20)
.equ S_AMP, 0
.equ S_LOCKED, 1
.equ S_VERSION, 2
.equ NPARAM, 8                      @ the Lite-family blocks' parameters (version_knob.py checks Entry 4's tables)
.equ SLIDER, 0xb0                   @ the knob draw's slider value (float 0..1) on its stack
.equ TRACE, 0x29f04000              @ the trace ring (1 KB to 0x29f04400): sdram-top between trace_send's log and
.equ TR_MAGIC, 0x52544b56           @ floor_sharc's control block; the v1 dumps show it untouched (the power-on 0x55 noise)
.equ TR_N, 63

    .text
    .align 2
@ ---- the press -------------------------------------------------------------------------------------------------------
vk_key:                             @ the listener: r2 the code (12), r4 the event, r5 the panel
    push {r0-r5, r12, lr}
    ldrb r0, [r5, #P_SHOWN]
    cmp r0, #0
    beq key_stock
    ldrb r0, [r5, #P_KIND]
    cmp r0, #0
    bne key_stock
    ldrb r0, [r5, #P_PAGE]
    cmp r0, #0
    bne key_stock
    ldrb r0, [r5, #P_ARM]
    cmp r0, #0
    beq key_stock
    ldrb r0, [r5, #P_HELD]
    cmp r0, #0
    bne key_stock
    bl vk_selkind                   @ r0 0 none, 1 Full / Pedal, 2 Lite family
    cmp r0, #0
    beq key_stock
    mov r4, r0
    bl vk_lockon
    cmp r4, #2
    beq 1f
    cmp r0, #0
    beq key_stock                   @ Full / Pedal with the lock Off: the stock press
1:  movs r0, #0                     @ ours: knob 1 disarmed, as the stock does after a release
    strb r0, [r5, #P_ARM]
    ldrb r1, [r5, #P_TURNS]
    strb r0, [r5, #P_TURNS]
    cmp r1, #0
    bne key_done                    @ turned a little while pressed: nothing
    bl vk_now
    bl vk_next
    bl vk_bind
    mov r0, r5
    movs r1, #1
    ldr r3, =REDRAW
    blx r3
key_done:
    pop {r0-r5, r12, lr}
    ldr pc, =KEY_DONE
key_stock:
    pop {r0-r5, r12, lr}
    ldr pc, =KEY_STOCK

vk_next:                            @ r0 the state, r4 the kind (1 / 2) -> r0 the next state (r0-r3)
    push {r0, lr}
    bl vk_lockon
    mov r1, r0
    pop {r0, lr}
    cmp r1, #0
    beq 2f
    cmp r0, #S_AMP                  @ lock On: Locked -> Amp -> Version (Lite family) -> Locked
    bne 4f
    cmp r4, #2
    bne 3f
    movs r0, #S_VERSION
    bx lr
4:  cmp r0, #S_LOCKED
    beq 5f
3:  movs r0, #S_LOCKED
    bx lr
2:  cmp r0, #S_AMP                  @ lock Off: Amp <-> Version
    bne 5f
    movs r0, #S_VERSION
    bx lr
5:  movs r0, #S_AMP
    bx lr

@ ---- the turn --------------------------------------------------------------------------------------------------------
vk_turn:                            @ r0 the panel, r1 the knob, r2 the delta, r3 1 for press-and-turn
    cmp r1, #0
    bne turn_stock
    push {r0-r5, r12, lr}
    ldrb r4, [r0, #P_KIND]
    cmp r4, #0
    bne turn_go
    ldrb r4, [r0, #P_PAGE]
    cmp r4, #0
    bne turn_go
    bl vk_selkind
    cmp r0, #0
    beq turn_go
    mov r4, r0
    bl vk_now
    cmp r0, #S_LOCKED
    beq turn_no                     @ locked: neither a turn nor a press-and-turn
    cmp r0, #S_VERSION
    bne turn_go
    cmp r4, #2
    bne turn_go
    ldr r3, [sp, #12]
    cmp r3, #0
    bne turn_no                     @ Version: no press-and-turn (a snapshot cannot change a block's type)
    ldr r0, [sp]                    @ the version step's own door: the panel shown, knob 1 not pressed, no key held,
    ldrb r1, [r0, #P_SHOWN]         @ and knob 1 last drawn as "Version" for this very selection (vk_drawn)
    cmp r1, #0
    beq turn_no
    ldrb r1, [r0, #P_ARM]
    cmp r1, #0
    bne turn_no
    ldrb r1, [r0, #P_HELD]
    cmp r1, #0
    bne turn_no
    bl vk_shown
    cmp r0, #0
    beq turn_no
    ldr r0, [sp, #8]
    bl vk_step
turn_no:
    pop {r0-r5, r12, lr}
    bx lr
turn_go:
    pop {r0-r5, r12, lr}
turn_stock:
    push.w {r4-r9, lr}
    mov r4, r0
    sub sp, #0x74
    ldr pc, =TURN_REST

@ ---- the selection store ---------------------------------------------------------------------------------------------
vk_sel:                             @ (r0 the block, r1 its path): the state starts again; so do the drawn mark and,
    push {r3, r4, r5, lr}           @ unless the version step itself reselects (vk_busy), the number memory
    mov r4, r1
    mov r5, r0
    adr r3, vk_bound
    mov r12, #0
    strb r12, [r3]
    adr r3, vk_drawn
    strb r12, [r3]
    adr r3, vk_busy
    ldrb r3, [r3]
    cbnz r3, 1f
    adr r3, vk_mem
    strb r12, [r3, #5]
1:  movs r0, #0x0b                  @ T 0B: a selection store (block, path, the pending flag)
    mov r1, r5
    mov r2, r4
    adr r3, vk_pend
    ldrb r3, [r3]
    bl vk_tr
    ldr r12, =PRESET_OBJ
    blx r12
    ldr pc, =SEL_REST

@ ---- the knob draw ---------------------------------------------------------------------------------------------------
vk_text8:
    mov r1, r8
    b vk_text
vk_text7:
    mov r1, r7
vk_text:                            @ r1 the text, r4 the knob, r5 its block's descriptor; sp the draw's frame
    push {r1}
    bl vk_drawstate                 @ r0 0 stock, 1 locked, 2 version (r1 its place); keeps r4, r5
    pop {r12}
    cmp r0, #0
    beq text_set
    cmp r0, #2
    beq text_ver
    adr r0, vk_buf                  @ locked: the mark, then the stock text, cut to the setter's room
    adr r1, vk_mark
    movs r3, #BUF - 1
1:  ldrb r2, [r1], #1
    cmp r2, #0
    beq 2f
    strb r2, [r0], #1
    subs r3, #1
    b 1b
2:  mov r1, r12
3:  cmp r3, #0
    beq 4f
    ldrb r2, [r1], #1
    cmp r2, #0
    beq 4f
    strb r2, [r0], #1
    subs r3, #1
    b 3b
4:  movs r2, #0
    strb r2, [r0]
    adr r12, vk_buf
    b text_set
text_ver:                           @ version: its name, and the slider at its place (0, 0.5, 1)
    adr r12, vk_vnames
    add r12, r12, r1, lsl #3
    movs r0, #0
    cmp r1, #0
    beq 5f
    mov r0, #0x3f000000
    cmp r1, #1
    beq 5f
    mov r0, #0x3f800000
5:  str r0, [sp, #SLIDER]
text_set:
    mov r1, r12
    mov r0, r4
    ldr r3, =VALUE_TEXT
    blx r3
    ldr pc, =TEXT_RET

vk_name:                            @ sl the name, r4 the knob, r5 its block's descriptor
    bl vk_drawstate
    mov r1, r10
    cmp r0, #2
    bne 1f
    adr r1, vk_vlabel
1:  mov r0, r4
    ldr r3, =NAME_TEXT
    blx r3
    ldr pc, =NAME_RET

vk_drawstate:                       @ r4 the knob, r5 the descriptor -> r0 0 / 1 locked / 2 version, r1 its place
    push {r4, lr}                   @ (r0-r3)
    cmp r4, #0
    bne 0f
    ldr r1, =PANEL
    ldrb r0, [r1, #P_KIND]
    cmp r0, #0
    bne 0f
    ldrb r0, [r1, #P_PAGE]
    cmp r0, #0
    bne 0f
    bl vk_late                      @ a pending restore, once the new type shows
    ldr r0, [r5]                    @ the block's preset id: bytes 1..4
    lsrs r0, r0, #8
    ldrb r1, [r5, #4]
    orr r0, r0, r1, lsl #24
    bl vk_kind                      @ r0 kind, r1 place
    cmp r0, #0
    beq 0f
    mov r4, r0
    push {r1}
    bl vk_now
    pop {r1}
    cmp r0, #S_LOCKED
    beq 1f
    cmp r0, #S_VERSION
    bne 8f
    cmp r4, #2
    bne 8f
    push {r1}
    bl vk_markdrawn                 @ knob 1 shows "Version": marked for this selection (the turn's door)
    pop {r1}
    movs r0, #2
    pop {r4, pc}
1:  bl vk_undraw
    movs r0, #1
    pop {r4, pc}
8:  bl vk_undraw                    @ knob 1 of the first page drawn as anything else: no mark
0:  movs r0, #0
    pop {r4, pc}

vk_markdrawn:                       @ (r0-r3)
    adr r2, vk_drawn
    ldr r3, =SEL_WORD
    ldr r0, [r3]
    str r0, [r2, #4]
    ldrb r0, [r3, #4]
    strb r0, [r2, #1]
    movs r0, #1
    strb r0, [r2]
    bx lr

vk_undraw:                          @ (r0) keeps r1-r3
    adr r0, vk_drawn
    push {r1}
    movs r1, #0
    strb r1, [r0]
    pop {r1}
    bx lr

vk_shown:                           @ -> r0 1 when knob 1 was last drawn as "Version" for the selection now (r0-r3)
    adr r2, vk_drawn
    ldrb r0, [r2]
    cbz r0, 2f
    ldr r3, =SEL_WORD
    ldr r0, [r2, #4]
    ldr r1, [r3]
    cmp r0, r1
    bne 1f
    ldrb r0, [r2, #1]
    ldrb r1, [r3, #4]
    cmp r0, r1
    bne 1f
    movs r0, #1
    bx lr
1:  movs r0, #0
2:  bx lr

@ ---- the version step ------------------------------------------------------------------------------------------------
@ frame: sp+0 the key (20 B), sp+20 get_param's out (12 B), sp+32 the query (12 B), sp+44 the path byte (4 B), sp+48
@ the descriptor (52 B), sp+100 the model (u16)
vk_step:                            @ r0 the delta (its sign)
    push {r4-r8, lr}
    sub sp, #104
    mov r8, r0
    movs r0, #0
    movs r1, #0
1:  str r0, [sp, r1]
    adds r1, #4
    cmp r1, #104
    blo 1b
    add r0, sp, #44
    ldr r3, =SEL_BLOCK
    blx r3
    mov r5, r0                      @ the block
    ldr r3, =PRESET_OBJ
    blx r3
    mov r4, r0                      @ ctx
    mov r1, r5
    add r2, sp, #48
    ldr r3, =BLOCK_DESC
    blx r3
    cmp r0, #0
    blt step_ret
    ldr r0, [sp, #48]
    lsrs r0, r0, #8
    ldrb r1, [sp, #52]
    orr r0, r0, r1, lsl #24
    bl vk_kind
    cmp r0, #2
    bne step_ret
    mov r6, r1                      @ the block's version
    mvn r0, #1                      @ its capture number: parameter 0
    str r0, [sp, #32]
    mov r0, r4
    mov r1, r5
    add r2, sp, #32
    add r3, sp, #20
    ldr r12, =GET_PARAM
    blx r12
    cmp r0, #0
    blt step_ret
    ldr r0, [sp, #20]
    lsrs r0, r0, #8
    ldrb r1, [sp, #24]
    orr r0, r0, r1, lsl #24
    bl vk_versions                  @ -> the versions this number offers
    mov r7, r0
    bl vk_present                   @ the versions this image has a folder item for
    and r7, r7, r0
2:  cmp r8, #0                      @ the next version that way with its bit, or none
    blt 3f
    beq step_ret
    adds r6, #1
    cmp r6, #2
    bhi step_ret
    b 4f
3:  subs r6, #1
    bmi step_ret
4:  lsr r0, r7, r6
    lsls r0, r0, #31
    beq 2b
    adr r0, vk_anc                  @ the key, as the joystick makes it: {0, model u16, 0, 0, -1 x 4}
    ldr r0, [r0, r6, lsl #2]
    ldr r0, [r0, #4]
    add r1, sp, #100
    ldr r3, =ITEM_MODEL
    blx r3
    cmp r0, #0
    blt step_ret
    ldrh r0, [sp, #100]
    strb r0, [sp, #1]
    lsrs r0, r0, #8
    strb r0, [sp, #2]
    mvn r0, #0
    strb r0, [sp, #5]
    strb r0, [sp, #6]
    strb r0, [sp, #7]
    strb r0, [sp, #8]
    adr r0, vk_mem                  @ the number memory: this block's number from before its first step, kept while
    ldrb r1, [r0, #5]               @ the block stays selected and its number is the one the last step left (else
    cbz r1, 6f                      @ the number now starts it again)
    ldr r1, [r0]
    cmp r1, r5
    bne 6f
    ldrb r1, [r0, #4]
    ldrb r2, [sp, #44]
    cmp r1, r2
    bne 6f
    movs r2, #4
5:  add r1, r0, #16
    ldrb r1, [r1, r2]
    add r3, sp, #20
    ldrb r3, [r3, r2]
    cmp r1, r3
    bne 6f
    subs r2, #1
    bpl 5b
    b 7f
6:  str r5, [r0]
    ldrb r1, [sp, #44]
    strb r1, [r0, #4]
    movs r1, #1
    strb r1, [r0, #5]
    movs r2, #4
8:  add r3, sp, #20
    ldrb r1, [r3, r2]
    add r3, r0, #8
    strb r1, [r3, r2]
    subs r2, #1
    bpl 8b
7:  adr r0, vk_busy                 @ from here vk_keep puts the remembered number back, and the reselect keeps it
    movs r1, #1
    strb r1, [r0]
    adr r0, vk_pids                 @ the target: this version's preset id
    ldrh r0, [r0, r6, lsl #1]
    adr r1, vk_tgt
    str r0, [r1]
    mov r0, r4
    mov r1, r5
    mov r2, sp
    movs r3, #1
    ldr r12, =ASSIGN1
    bl vk_keep
    cmp r0, #0
    blt step_off                    @ refused (no DSP room): the stock left the block as it was
    adr r0, vk_mem                  @ the number it was left on (vk_idx: vk_restore's last read), for the next step's
    adr r1, vk_idx                  @ check; the late restore updates it once all is in place
    ldr r2, [r1]
    str r2, [r0, #16]
    ldr r2, [r1, #4]
    str r2, [r0, #20]
    ldrb r1, [sp, #44]              @ selected again, as the joystick does after its change
    mov r0, r5
    ldr r3, =RESELECT
    blx r3
    movs r0, #S_VERSION             @ still in Version on this block
    bl vk_bind
    bl vk_markdrawn
    ldr r0, =PANEL
    movs r1, #1
    ldr r3, =REDRAW
    blx r3
step_off:
    adr r0, vk_busy
    movs r1, #0
    strb r1, [r0]
step_ret:
    add sp, #104
    pop {r4-r8, pc}

@ ---- vk_versions: THE HOOK FOR THE STORE ------------------------------------------------------------------------------
@ r0 a capture number -> r0 a mask of the versions to offer for it (bit 0 A2 Lite, 1 Lite 16, 2 Lite 14). Today every
@ version the image has (vk_present cuts it). With "one capture, one number" (the store's versions, issue 76) this asks
@ the store which versions the number holds. Keeps r1-r12.
vk_versions:
    movs r0, #7
    bx lr

vk_present:                         @ -> r0 the versions with a folder item (vk_anc not 0) (r0-r3)
    adr r1, vk_anc
    movs r0, #0
    movs r2, #0
1:  ldr r3, [r1, r2, lsl #2]
    cmp r3, #0
    beq 2f
    movs r3, #1
    lsls r3, r2
    orrs r0, r3
2:  adds r2, #1
    cmp r2, #3
    blo 1b
    bx lr

@ ---- vk_keep: the stock type change with the capture number and the knob values carried over -------------------------
@ (r0 ctx, r1 block, r2 key, r3 the assignment's r3, r12 the assignment) -> its result. Reads the 8 parameters
@ (GET_PARAM), runs the assignment (the stock type change: its DSP check and its refusal stay stock), and on success
@ writes back each parameter that came out different and is still of its type (vk_set: a knob turn's set). In a version
@ step (vk_busy) the number is the number memory's (vk_mem: the block's number from before its first step, while it
@ stays selected and nobody changed the number). A number written back is then settled as a new block's is (a step of
@ 0 through the knob's own path): with the IR/NAM slot filter On a version that cannot play it takes the first number
@ it can, and stepping back brings the remembered number again. (Once vk_versions asks the store, a version without a
@ capture for the number is not offered at all.)
@ NOT kept yet (the stock change drops them): the block's controller entries (EXP, footswitch, MIDI, snapshot) and its
@ snapshot values. Their save and restore go at VK_SAVE_ASSIGN / VK_RESTORE_ASSIGN once the edit buffer's own copy is
@ mapped: the Floor dumps show only the UI's mirror (controller entries at 0x2818089c, 0x48 each; snapshot rows of 7
@ bytes at 0x2818df0c + 0x2d4 per snapshot), not where the per-snapshot values live.
@ frame: sp+0 8 x 8 B saved records (bytes 0..4 the record, byte 7 1 = read), sp+64 the query (12 B), sp+76 out (12 B)
@ v3: the restore runs twice. Right after the assignment (as v2: on the Floor nothing it wrote survived) and again,
@ late, from knob 1's next draws (vk_late) once the block's descriptor shows the new type: the pending record (vk_pend)
@ holds the saved values until a read-back finds them all in place (or 32 draws pass, or another block is selected).
@ Every stage leaves a record in the trace ring (vk_tr, TRACE): see version_knob.py TRACE_DOC.
@ frame: sp+0 8 x 8 B saved records (bytes 0..4 the record, byte 7 1 = read), sp+64 the query (12 B), sp+76 out (12 B)
vk_keep:
    push {r4-r11, lr}
    sub sp, #92
    mov r4, r0
    mov r5, r1
    mov r6, r2
    mov r7, r3
    mov r8, r12
    adr r0, vk_lockb                @ no late restore while in here
    movs r1, #1
    strb r1, [r0]
    movs r0, #1                     @ T 01: entered (block, target preset id, the selection word)
    mov r1, r5
    adr r2, vk_tgt
    ldr r2, [r2]
    ldr r3, =SEL_WORD
    ldr r3, [r3]
    bl vk_tr
    movs r9, #0
1:  bl keep_query                   @ r9 the parameter
    add r11, sp, r9, lsl #3
    movs r0, #0
    str r0, [r11]
    str r0, [r11, #4]
    mov r0, r4
    mov r1, r5
    add r2, sp, #64
    add r3, sp, #76
    ldr r12, =GET_PARAM
    blx r12
    mov r10, r0
    add r0, sp, #76                 @ T 02 i: read before (type, value, get's result)
    bl rec_tv
    mov r3, r10
    movs r0, #2
    orr r0, r0, r9, lsl #8
    bl vk_tr
    cmp r10, #0
    blt 2f
    add r0, sp, #76
    movs r2, #4
3:  ldrb r3, [r0, r2]
    strb r3, [r11, r2]
    subs r2, #1
    bpl 3b
    movs r2, #1
    strb r2, [r11, #7]
2:  add r9, #1
    cmp r9, #NPARAM
    blo 1b
    @ VK_SAVE_ASSIGN: the block's controller entries and snapshot values would be saved here (not built)
    adr r0, vk_busy                 @ the version step: the number memory's number instead of the number now
    ldrb r0, [r0]
    cbz r0, 4f
    ldrb r0, [sp, #7]
    cbz r0, 4f
    adr r0, vk_mem + 8
    mov r1, sp
    movs r2, #4
3:  ldrb r3, [r0, r2]
    strb r3, [r1, r2]
    subs r2, #1
    bpl 3b
4:  mov r0, r4
    mov r1, r5
    mov r2, r6
    mov r3, r7
    blx r8
    mov r10, r0
    mov r0, r5                      @ T 03: the assignment's result, the descriptor's preset id now
    bl vk_pidof
    mov r2, r0
    mov r1, r10
    movs r3, #0
    movs r0, #3
    bl vk_tr
    cmp r10, #0
    blt keep_ret
    adr r0, vk_pend                 @ pending: block, target, the saved records; byte 2: the late restore may end
    movs r1, #0                     @ when all is in place (the new type showed at once; else only after it wrote)
    strb r1, [r0, #1]
    adr r1, vk_tgt
    ldr r1, [r1]
    cmp r1, r2
    ite eq
    moveq r1, #1
    movne r1, #0
    strb r1, [r0, #2]
    str r5, [r0, #4]
    adr r1, vk_tgt
    ldr r1, [r1]
    str r1, [r0, #8]
    add r1, r0, #12
    movs r2, #60
    mov r12, sp
5:  ldr r3, [r12, r2]
    str r3, [r1, r2]
    subs r2, #4
    bpl 5b
    movs r1, #1
    strb r1, [r0]
    mov r0, r4                      @ now (T 14..17)
    mov r1, r5
    mov r2, sp
    movs r3, #0x10
    bl vk_restore
    @ VK_RESTORE_ASSIGN: the saved controller entries and snapshot values would be written back here (not built)
keep_ret:
    adr r0, vk_lockb
    movs r1, #0
    strb r1, [r0]
    mov r0, r10
    add sp, #92
    pop {r4-r11, pc}

keep_query:                         @ the query {-2, r9, 0} at the caller's sp+64, its out (sp+76) cleared
    mvn r0, #1
    str r0, [sp, #64]
    str r9, [sp, #68]
    movs r0, #0
    str r0, [sp, #72]
    str r0, [sp, #76]
    str r0, [sp, #80]
    str r0, [sp, #84]
    bx lr

@ (r0 ctx, r1 block, r2 the saved records, r3 the trace code base: 0x10 now, 0x20 late) -> r0 how many parameters
@ were not in place (each written). Per parameter read (T b+4), if of its type and different: vk_set (T b+5: its
@ result, the saved value, the stage reached), read back (T b+6). A number written is settled (T b+7: the adjust's
@ result, the number after). The number as it is at the end goes to vk_idx.
@ frame: sp+0 the query (12 B), sp+12 out (12 B), sp+24 the number written, sp+28 the count, sp+32 the base
vk_restore:
    push {r4-r11, lr}
    sub sp, #36
    mov r4, r0
    mov r5, r1
    mov r6, r2
    str r3, [sp, #32]
    movs r0, #0
    str r0, [sp, #24]
    str r0, [sp, #28]
    movs r9, #0
1:  add r11, r6, r9, lsl #3
    ldrb r0, [r11, #7]
    cmp r0, #0
    beq 6f
    bl rq
    mov r0, r4
    mov r1, r5
    mov r2, sp
    add r3, sp, #12
    ldr r12, =GET_PARAM
    blx r12
    mov r7, r0
    add r0, sp, #12
    bl rec_tv
    mov r3, r7
    ldr r0, [sp, #32]
    adds r0, #4
    orr r0, r0, r9, lsl #8
    bl vk_tr
    cmp r7, #0
    blt 6f
    add r0, sp, #12
    ldrb r1, [r0]
    ldrb r3, [r11]
    cmp r1, r3
    bne 6f                          @ another type now: leave it
    movs r2, #4
7:  ldrb r1, [r0, r2]
    ldrb r3, [r11, r2]
    cmp r1, r3
    bne 8f
    subs r2, #1
    bpl 7b
    b 6f                            @ in place
8:  ldr r0, [sp, #28]
    adds r0, #1
    str r0, [sp, #28]
    mov r0, r4
    mov r1, r5
    mov r2, sp
    mov r3, r11
    bl vk_set
    mov r7, r0
    mov r8, r1
    mov r0, r11
    bl rec_tv
    mov r1, r7
    mov r3, r8
    ldr r0, [sp, #32]
    adds r0, #5
    orr r0, r0, r9, lsl #8
    bl vk_tr
    bl rq
    mov r0, r4
    mov r1, r5
    mov r2, sp
    add r3, sp, #12
    ldr r12, =GET_PARAM
    blx r12
    mov r8, r0
    add r0, sp, #12
    bl rec_tv
    mov r3, r8
    ldr r0, [sp, #32]
    adds r0, #6
    orr r0, r0, r9, lsl #8
    bl vk_tr
    cmp r9, #0
    bne 6f
    cmp r7, #0
    blt 6f
    movs r0, #1
    str r0, [sp, #24]
6:  add r9, #1
    cmp r9, #NPARAM
    blo 1b
    movs r9, #0
    movs r7, #0
    ldr r0, [sp, #24]               @ the number written back: settled as a new block's is (the IR/NAM filter, On,
    cbz r0, 9f                      @ moves a number the version cannot play to the first it can; Off: no change)
    bl rq
    sub sp, #8
    movs r0, #1
    str r0, [sp]
    mov r0, r4
    mov r1, r5
    add r2, sp, #8
    movs r3, #0
    ldr r12, =CORE_ADJUST
    blx r12
    add sp, #8
    mov r7, r0
9:  bl rq                           @ the number now -> vk_idx
    mov r0, r4
    mov r1, r5
    mov r2, sp
    add r3, sp, #12
    ldr r12, =GET_PARAM
    blx r12
    adr r0, vk_idx
    ldr r1, [sp, #12]
    str r1, [r0]
    ldr r1, [sp, #16]
    str r1, [r0, #4]
    ldr r0, [sp, #24]
    cbz r0, 2f
    add r0, sp, #12
    bl rec_tv
    mov r1, r7
    movs r3, #0
    ldr r0, [sp, #32]
    adds r0, #7
    bl vk_tr
2:  ldr r0, [sp, #28]
    add sp, #36
    pop {r4-r11, pc}

rq:                                 @ the query {-2, r9, 0} at the caller's sp+0, its out (sp+12) cleared
    mvn r0, #1
    str r0, [sp]
    str r9, [sp, #4]
    movs r0, #0
    str r0, [sp, #8]
    str r0, [sp, #12]
    str r0, [sp, #16]
    str r0, [sp, #20]
    bx lr

rec_tv:                             @ r0 a record {type, value} -> r1 the type, r2 the value (keeps r0, r3)
    push {r3}
    ldrb r1, [r0]
    ldrb r2, [r0, #4]
    ldrb r3, [r0, #3]
    orr r2, r3, r2, lsl #8
    ldrb r3, [r0, #2]
    orr r2, r3, r2, lsl #8
    ldrb r3, [r0, #1]
    orr r2, r3, r2, lsl #8
    pop {r3}
    bx lr

@ ---- the late restore: from knob 1's draw (vk_drawstate), r5 the drawn block's descriptor; keeps r4-r12 -------------
vk_late:
    push {r4-r8, lr}
    adr r6, vk_pend
    ldrb r0, [r6]
    cmp r0, #0
    beq 9f
    adr r0, vk_lockb
    ldrb r1, [r0]
    cmp r1, #0
    bne 9f
    movs r1, #1
    strb r1, [r0]
    ldr r3, =SEL_WORD
    ldr r7, [r3]
    ldr r0, [r6, #4]
    cmp r0, r7
    beq 1f
    movs r1, #2                     @ another block selected: dropped (T 0A 2)
    b 7f
1:  ldr r0, [r5]                    @ the drawn block's preset id
    lsrs r0, r0, #8
    ldrb r1, [r5, #4]
    orr r8, r0, r1, lsl #24
    ldrb r2, [r6, #1]
    adds r2, #1
    strb r2, [r6, #1]
    movs r0, #8                     @ T 08: a late look (preset id drawn, the look's number, the target)
    mov r1, r8
    ldr r3, [r6, #8]
    bl vk_tr
    ldr r0, [r6, #8]
    cmp r8, r0
    bne 5f                          @ not the new type yet
    ldr r3, =PRESET_OBJ
    blx r3
    mov r1, r7
    add r2, r6, #12
    movs r3, #0x20                  @ T 24..27
    bl vk_restore
    cmp r0, #0
    beq 3f
    movs r0, #1                     @ it wrote: it may end once a look finds all in place
    strb r0, [r6, #2]
    b 5f
3:  ldrb r0, [r6, #2]
    cmp r0, #0
    beq 5f                          @ in place, but the new type's defaults may not have come yet
    adr r0, vk_mem                  @ all in place: the memory's "left on" number is the number now
    ldrb r1, [r0, #5]
    cbz r1, 2f
    ldr r1, [r0]
    cmp r1, r7
    bne 2f
    adr r1, vk_idx
    ldr r2, [r1]
    str r2, [r0, #16]
    ldr r2, [r1, #4]
    str r2, [r0, #20]
2:  movs r1, #0                     @ done (T 0A 0)
    b 7f
5:  ldrb r2, [r6, #1]
    cmp r2, #32
    blo 8f
    movs r1, #1                     @ too many looks (T 0A 1)
7:  movs r0, #0
    strb r0, [r6]
    ldrb r2, [r6, #1]
    movs r3, #0
    movs r0, #0x0a
    bl vk_tr
8:  adr r0, vk_lockb
    movs r1, #0
    strb r1, [r0]
9:  pop {r4-r8, pc}

@ ---- the trace ring (SDRAM, read with the peek): header {magic 'VKTR', count, 0, 0}, then TR_N records of 16 B ------
@ {code | parameter << 8 | count << 16, a, b, c}; record k at TRACE + 16 + 16 * (k mod TR_N). Keeps every register.
vk_tr:
    push {r0, r4, r5, r6, lr}
    ldr r4, =TRACE
    ldr r6, =TR_MAGIC
    ldr r5, [r4]
    cmp r5, r6
    beq 1f
    str r6, [r4]
    movs r5, #0
    str r5, [r4, #4]
    str r5, [r4, #8]
    str r5, [r4, #12]
1:  ldr r5, [r4, #4]
    adds r6, r5, #1
    str r6, [r4, #4]
    orr r0, r0, r5, lsl #16
    movs r6, #TR_N
    udiv lr, r5, r6
    mls r5, lr, r6, r5
    add r4, r4, #16
    add r4, r4, r5, lsl #4
    str r0, [r4]
    str r1, [r4, #4]
    str r2, [r4, #8]
    str r3, [r4, #12]
    pop {r0, r4, r5, r6, pc}

@ (ctx, block, query, saved record {type, value}) -> r0 the store's result (< 0 on failure), r1 the stage reached (1 not
@ ready, 2 ctx not ok, 3 resolve failed, 5 the id lookup failed, 6 the store refused, 7 a Model number above MODEL_MAX
@ refused (nothing stored), 4 stored and announced).
@ v5: the store takes the stock's inner record {u8 type, 3 pad, u32 value at +4} (0x281439b4 makes it from the outer
@ {type, value at +1} that GET_PARAM / SET_VALUE use); v4 passed the outer one: the Floor stored 0.0 and Model 128.
@ v4: a knob turn's own store (0x2814ad70: the id lookup 0x2813d05c, then 0x28120ea4 into engine + 0x505c with the
@ new record), then its announcement (SET_VALUE, as 0x2814b134 does after it). v3 called only the announcement: on the
@ Floor it returned 0 and the value stayed (T 25 stage 4, T 26 unchanged).
@ T 09 p=index (engine, id, the lookup's result); T 0C p=index (the store's result, the announcement's, the value as
@ stored: the inner record's word at +4).
@ frame: [sp], [sp+4], [sp+8] the store's 5th..7th arguments, sp+0x10 resolved (8 B), sp+0x18 the id, sp+0x1c the
@ lookup's buffer (0x50 B), sp+0x6c the inner record (8 B)
vk_set:
    push {r4-r11, lr}
    sub sp, #0x6c + 8
    mov r4, r0
    mov r5, r1
    mov r6, r2
    mov r7, r3
    ldr r3, =ENGINE
    blx r3
    mov r8, r0
    ldr r3, =READY
    blx r3
    movs r11, #1
    cmp r0, #0
    beq 9f
    mov r0, r4
    ldr r3, =CTX_OK
    blx r3
    movs r11, #2
    cmp r0, #0
    beq 9f
    mov r0, r8
    mov r1, r5
    ldr r2, [r6]
    add r3, sp, #0x10
    ldr r12, =RESOLVE
    blx r12
    movs r11, #3
    cmp r0, #0
    blt 1f
    mov r0, r4
    ldr r3, =CTX_LOCK
    blx r3
    mvn r0, #0
    str r0, [sp, #0x18]
    mov r0, r8
    add r1, sp, #0x10
    add r2, sp, #0x1c
    add r3, sp, #0x18
    ldr r12, =ID_OF
    blx r12
    mov r9, r0
    mov r3, r0                      @ T 09
    mov r1, r8
    ldr r2, [sp, #0x18]
    ldr r0, [r6, #4]
    lsls r0, r0, #8
    orr r0, r0, #9
    bl vk_tr
    movs r11, #5
    cmp r9, #0
    blt 2f
    mov r0, r7                      @ v5: the store's record is the stock's own form {u8 type, 3 pad, u32 value at +4},
    add r1, sp, #0x6c               @ made from the saved {type, value at +1} by the stock's own converter (0x2814ad70
    ldr r12, =REC_IN                @ does the same with the number now)
    blx r12
    movs r11, #7                    @ the guard: never a Model number above MODEL_MAX (slot 128 is never a version)
    movs r9, #0
    subs r9, #1
    movs r10, #0
    ldrb r0, [sp, #0x6c]
    cmp r0, #2
    bne 4f
    ldr r0, [r6, #4]
    cmp r0, #0
    bne 4f
    ldr r0, [sp, #0x70]
    cmp r0, #MODEL_MAX
    bhi 3f
4:  ldrb r0, [r6, #8]               @ the store, as the turn's: (engine + 0x505c, id, 0, index; byte 8 == 0, &record, 1)
    cmp r0, #0
    ite eq
    moveq r0, #1
    movne r0, #0
    str r0, [sp]
    add r0, sp, #0x6c
    str r0, [sp, #4]
    movs r0, #1
    str r0, [sp, #8]
    add r0, r8, #0x5000
    add r0, r0, #0x5c
    ldr r1, [sp, #0x18]
    movs r2, #0
    ldr r3, [r6, #4]
    ldr r12, =STORE_SET
    blx r12
    mov r9, r0
    movs r11, #6
    movs r10, #0
    cmp r9, #0
    blt 3f
    mov r0, r8                      @ the announcement, as 0x2814b134's
    mov r1, r5
    mov r2, r6
    mov r3, r7
    ldr r12, =SET_VALUE
    blx r12
    mov r10, r0
    movs r11, #4
3:  ldr r3, [sp, #0x70]             @ T 0C: the value as stored (the record's word at +4)
    mov r1, r9
    mov r2, r10
    ldr r0, [r6, #4]
    lsls r0, r0, #8
    orr r0, r0, #0x0c
    bl vk_tr
2:  mov r0, r4
    ldr r3, =CTX_UNLOCK
    blx r3
    mov r0, r9
    b 1f
9:  mvn r0, #0
1:  mov r1, r11
    add sp, #0x6c + 8
    pop {r4-r11, pc}

@ ---- trial only: the stock store's calls logged (version_knob_live.py puts a b.w here in 0x28120ea4's first word, its
@ push.w; the build does not). T 30 p=index (store, id, r2); T 31 p=[sp] (the record's raw words 0 and 1, [sp+8]).
@ Then the push.w it replaced, and on into 0x28120ea8.
vk_logset:
    push {r0-r3, lr}
    lsls r0, r3, #8
    orr r0, r0, #0x30
    ldr r3, [sp, #8]
    mov r12, r1
    ldr r1, [sp]
    mov r2, r12
    bl vk_tr
    ldr r0, [sp, #20]               @ the caller's [sp] (the flag), [sp+4] (&record), [sp+8]
    lsls r0, r0, #8
    orr r0, r0, #0x31
    ldr r12, [sp, #24]              @ the record's raw 8 bytes, as two words
    ldr r1, [r12]
    ldr r2, [r12, #4]
    ldr r3, [sp, #28]
    bl vk_tr
    pop {r0-r3, lr}
    push.w {r4, r5, r6, r7, r8, r9, lr}
    ldr pc, =STORE_REST

vk_pidof:                           @ r0 a block -> r0 its preset id from its descriptor, 0 none (r0-r3)
    push {r4, lr}
    sub sp, #DESC + 4
    mov r4, r0
    movs r0, #0
    movs r1, #0
5:  str r0, [sp, r1]
    adds r1, #4
    cmp r1, #DESC
    bne 5b
    ldr r3, =PRESET_OBJ
    blx r3
    mov r1, r4
    mov r2, sp
    ldr r3, =BLOCK_DESC
    blx r3
    cmp r0, #0
    blt 6f
    ldr r0, [sp]
    lsrs r0, r0, #8
    ldrb r1, [sp, #4]
    orr r0, r0, r1, lsl #24
    b 7f
6:  movs r0, #0
7:  add sp, #DESC + 4
    pop {r4, pc}

@ ---- the browser's block-type cards ----------------------------------------------------------------------------------
vk_assign:                          @ al_assign's call for an entry not of its captures: (ctx, block, key, r3)
    push {r0-r4, lr}
    ldr r4, [sp, #24 + AL_LR]       @ al_assign's caller
    ldr r0, =AL_RET1
    cmp r4, r0
    beq 1f
    ldr r0, =AL_RET2
    cmp r4, r0
    beq 1f
    ldr r0, =AL_RET3
    cmp r4, r0
    bne as_old
1:  ldr r0, [sp, #8]                @ the key: (12, 2) and the index of a folder item
    ldrb r1, [r0, #0xc]
    cmp r1, #12
    bne as_old
    ldrb r1, [r0, #0xd]
    cmp r1, #2
    bne as_old
    ldr r2, [r0, #0x10]
    ldr r12, =FOLDER_PTR
    ldr r1, [r12]
    ldr r3, [r12, #CNT_OFF]
    cmp r2, r3
    bhs as_old
    add r2, r2, r2, lsl #1
    add r2, r1, r2, lsl #4
    ldr r2, [r2, #4]                @ its model word
    adr r1, vk_anc
    movs r3, #0
2:  ldr r0, [r1, r3, lsl #2]
    cmp r0, #0
    beq 3f
    ldr r0, [r0, #4]
    cmp r0, r2
    beq 4f
3:  adds r3, #1
    cmp r3, #3
    blo 2b
    b as_old                        @ not a Lite-family block type
4:  adr r0, vk_pids                 @ the target: the card's preset id
    ldrh r0, [r0, r3, lsl #1]
    adr r1, vk_tgt
    str r0, [r1]
    ldr r0, [sp, #4]                @ the block: of the Lite family
    bl vk_blockkind
    cmp r0, #2
    bne as_old
    pop {r0-r3}
    adr r12, vk_old
    ldr r12, [r12]
    bl vk_keep
    pop {r4, pc}
as_old:
    pop {r0-r4, lr}
    adr r12, vk_old
    ldr r12, [r12]
    bx r12

@ ---- the selection and its state -------------------------------------------------------------------------------------
vk_selkind:                         @ -> r0 the selected block's kind (0 none, 1 Full / Pedal, 2 Lite family), r1 its
    push {r4, lr}                   @ place (r0-r3); a block's second model (path byte not 0) is none
    sub sp, #8
    movs r0, #0
    str r0, [sp]
    mov r0, sp
    ldr r3, =SEL_BLOCK
    blx r3
    ldrb r1, [sp]
    add sp, #8
    cmp r1, #0
    bne 1f
    pop {r4, lr}
    b vk_blockkind
1:  movs r0, #0
    pop {r4, pc}

vk_blockkind:                       @ r0 a block -> r0 its kind, r1 its place (r0-r3)
    push {r4, lr}
    sub sp, #DESC + 4
    mov r4, r0
    movs r0, #0
    movs r1, #0
5:  str r0, [sp, r1]
    adds r1, #4
    cmp r1, #DESC
    bne 5b
    ldr r3, =PRESET_OBJ
    blx r3
    mov r1, r4
    mov r2, sp
    ldr r3, =BLOCK_DESC
    blx r3
    cmp r0, #0
    blt 6f
    ldr r0, [sp]
    lsrs r0, r0, #8
    ldrb r1, [sp, #4]
    orr r0, r0, r1, lsl #24
    bl vk_kind
    b 7f
6:  movs r0, #0
7:  add sp, #DESC + 4
    pop {r4, pc}

vk_kind:                            @ r0 a preset id -> r0 0 / 1 Full or Pedal / 2 Lite family, r1 its place (r0-r3)
    adr r2, vk_pids
    movs r1, #0
1:  ldrh r3, [r2], #2
    cmp r3, #0
    beq 0f
    cmp r0, r3
    beq 2f
    adds r1, #1
    b 1b
2:  cmp r1, #3
    ite lo
    movlo r0, #2
    movhs r0, #1
    bx lr
0:  movs r0, #0
    bx lr

vk_now:                             @ -> r0 the state of the selected block (r0-r3)
    adr r2, vk_bound
    ldrb r0, [r2]
    cmp r0, #0
    beq 1f
    ldr r3, =SEL_WORD
    ldr r1, [r3]
    ldr r0, [r2, #4]
    cmp r0, r1
    bne 1f
    ldrb r1, [r3, #4]
    ldrb r0, [r2, #2]
    cmp r0, r1
    bne 1f
    ldrb r0, [r2, #1]
    bx lr
1:  push {lr}                       @ none yet for this selection: Locked with the lock On, else Amp
    bl vk_lockon
    pop {lr}
    cmp r0, #0
    ite ne
    movne r0, #S_LOCKED
    moveq r0, #S_AMP
    bx lr

vk_bind:                            @ r0 the state, for the selection now (r0-r3)
    adr r2, vk_bound
    strb r0, [r2, #1]
    ldr r3, =SEL_WORD
    ldr r1, [r3]
    str r1, [r2, #4]
    ldrb r1, [r3, #4]
    strb r1, [r2, #2]
    movs r1, #1
    strb r1, [r2]
    bx lr

vk_lockon:                          @ -> r0 the lock setting (0 / 1): its field of the pack word (settings.py), read
    push {r1, r12, lr}              @ with a plain load as ir_filter's if_value; no pack magic or past max: the default
    ldr r12, vk_on
    ldr r12, [r12]
    adr r1, vk_fld
    lsrs r0, r12, #27
    cmp r0, #0xa
    bne 1f
    ldrb r0, [r1, #0]
    lsr r12, r12, r0
    ldrb r0, [r1, #1]
    and r12, r12, r0
    ldrb r0, [r1, #2]
    eor r12, r12, r0
    ldrb r0, [r1, #3]
    add r12, r12, r0
    ldrb r0, [r1, #4]
    cmp r12, r0
    bls 2f
1:  ldrb r12, [r1, #5]
2:  mov r0, r12
    pop {r1, r12, pc}

    .ltorg
    .align 2
vk_on:      .word 0                 @ the lock setting's pack word value address (the build writes it)
vk_old:     .word 0                 @ the amp list's old assign target (the build writes it)
vk_anc:     .word 0, 0, 0           @ the folder's NAM A2 Lite / Lite 16 / Lite 14 items (the build writes them)
vk_bound:   .byte 0                 @ 1: vk_state is for the selection below
vk_state:   .byte 0
vk_path:    .byte 0
            .byte 0
vk_selw:    .word 0
vk_fld:     .byte 0, 0, 0, 0, 0, 0  @ the field: lsb, mask, default - min, min, max, default (the build writes them)
            .align 1
vk_pids:    .hword 380, 516, 572, 383, 768, 0   @ A2 Lite, Lite 16, Lite 14 (the versions, in order), A2 Full, Pedal
vk_mark:    .asciz "LOCK "
vk_vlabel:  .asciz "Version"
            .align 3
vk_vnames:  .asciz "A2 Lite"            @ 8 bytes each
            .asciz "Lite 16"
            .asciz "Lite 14"
    .align 2
vk_drawn:   .byte 0, 0, 0, 0            @ 1: knob 1 last drawn as "Version"; its path; then the selection word
            .word 0
vk_mem:     .word 0                     @ the number memory: the block, its path, 1 = set, pad, the number from before
            .byte 0, 0, 0, 0            @ the first step (8 B), the number the last step left it on (8 B)
            .space 16
vk_busy:    .byte 0, 0, 0, 0            @ 1: inside a version step
vk_lockb:   .byte 0, 0, 0, 0            @ 1: inside vk_keep or vk_late (no late restore)
vk_tgt:     .word 0                     @ the type change's target preset id
vk_idx:     .word 0, 0                  @ the number as vk_restore left it
vk_pend:    .byte 0, 0, 0, 0            @ the pending restore: 1 = pending, the late looks, pad; the block; the target;
            .word 0, 0                  @ the saved records (8 x 8 B)
            .space 64
vk_buf:     .space BUF
