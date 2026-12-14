@ beta.7: value-band pitches for the diode test and the resistance mode, plus a guarded INA calibration write.
@ own_tone: +0 band of the newest reading (-1 none), +4 the same band once it has held for SETTLE ticks
@ (-1 before), +8 band last sounded, +12 its Hz, +16 tick of the last band change.
@ Band unit = tenths of the displayed base unit (0.1 ohm, 0.1 mV). Every external branch precedes the literal pool.

@ r0 = value -> r0 = band 0..6. Clobbers r2, r3, ip.
own_band_of:
    ldr r3, =own_limits
    mov r2, #0
own_band_loop:
    ldr ip, [r3, r2, lsl #2]
    cmp r0, ip
    blo own_band_done
    add r2, r2, #1
    cmp r2, #6
    blo own_band_loop
own_band_done:
    mov r0, r2
    bx lr

@ r0 = value, r4 = own_tone. A neighbouring band is entered only 1/16 past its edge. Returns r0 = band, r1 = settled band or -1.
own_band_update:
    push {r5, r6, lr}
    mov r5, r0
    bl own_band_of
    mov r6, r0
    ldr r1, [r4]
    cmp r1, #0
    blt own_band_store
    cmp r6, r1
    beq own_band_store
    subgt r0, r5, r5, lsr #4
    addlt r0, r5, r5, lsr #4
    bl own_band_of
    ldr r1, [r4]
    cmp r6, r1
    blt own_band_down
    cmp r0, r1
    movle r6, r1
    b own_band_store
own_band_down:
    cmp r0, r1
    movge r6, r1
own_band_store:
    ldr r3, =0x805abbc8
    ldr r3, [r3]
    cmp r6, r1
    mvnne r1, #0
    strne r3, [r4, #16]
    bne own_band_settle
    ldr r2, [r4, #16]
    sub r3, r3, r2
    cmp r3, #SETTLE
    mvnlo r1, #0
own_band_settle:
    str r1, [r4, #4]
    str r6, [r4]
    mov r0, r6
    pop {r5, r6, pc}

@ Replaces 'bl 0x80060958' in the sound gate (0x80006e80). Must keep r1, r2, r4, r5; returns r6 = Hz.
own_freq:
    ldr ip, [sp, #12]
    ldr r3, =0x80003a78
    cmp ip, r3
    ldrne r3, =0x80060cb0
    cmpne ip, r3
    ldrne r3, =own_resist_ret
    cmpne ip, r3
    ldrhne r6, [r0, #-2]
    bxne lr
    ldr r3, =own_tone
    ldr ip, [r3]
    cmp ip, #0
    movlt ip, #0
    str ip, [r3, #8]
    ldr r0, =own_freqs
    ldr r6, [r0, ip, lsl #2]
    str r6, [r3, #12]
    bx lr

@ Entry of the diode classifier: band bookkeeping; a settled reading >= 700 mV counts as a junction (one beep).
own_sort:
    push {r0-r4, lr}
    ldr r4, =own_tone
    ldr r1, =0x7fffff
    cmp r0, r1
    mvneq r1, #0
    streq r1, [r4]
    streq r1, [r4, #4]
    beq own_sort_done
    add r0, r0, r0, lsl #2
    lsl r0, r0, #1
    bl own_band_update
    cmp r0, r1
    cmpeq r5, #0x3f800000
    moveq r5, #0x3f000000
own_sort_done:
    pop {r0-r4, pc}

@ Hook for 'bne 0x80060cb4' at 0x80060ca0: the policy asked for no new tone. Re-tune a held tone, or beep once more
@ when a held part settles in another band.
own_retune:
    ldr r4, =own_tone
    ldr r0, [r4]
    cmp r0, #0
    blt 0x80060cb4
    ldr r1, [r4, #8]
    cmp r0, r1
    beq 0x80060cb4
    ldrb r2, [fp, #10]
    cmp r2, #2
    beq 0x80060ca4
    cmp r2, #1
    ldreq r1, [r4, #4]
    cmpeq r0, r1
    bne 0x80060cb4
    b 0x80060ca4

@ Hook for 'bne 0x80060cb4' at 0x80060c78: reply outside the diode owner. fp = UI state. Resistance = UI mode 1, config 0x0c or 0x22.
own_resist:
    ldr r4, =own_tone
    ldr r1, =0x805aae8c
    ldr r1, [r1, #8]
    cmp r1, #12
    cmpne r1, #0x22
    ldrbeq r0, [fp]
    cmpeq r0, #1
    bne own_resist_reset
    ldr r0, =0x805abeb8
    ldr r0, [r0]
    cmp r0, #0
    beq own_resist_reset
    ldr r1, [r0, #20]
    cmp r1, #0
    bne own_resist_reset
    ldr r1, [r0, #8]
    ldr r2, =0x8005d048
    cmp r1, r2
    bne own_resist_reset
    ldr r7, =0x805ac714
    ldr r0, [r7, #28]
    ldr r1, =0x7fffff
    cmp r0, r1
    beq own_resist_reset
    cmp r0, #0
    movlt r0, #0
    ldr r1, =0x805aae8c
    ldr r1, [r1, #8]
    cmp r1, #0x22
    bne own_resist_normal
    @ Highspeed + manual range: the display divides by 27.977 and shows OL above 59008 ohm.
    ldr r2, =366
    mul r1, r0, r2
    lsr r0, r1, #10
    ldr r2, =590080
    cmp r0, r2
    bhi own_resist_reset
    b own_resist_band
own_resist_normal:
    ldr r2, [r7, #32]
own_resist_scale:
    cmp r2, #0
    beq own_resist_band
    cmp r0, #0x100000
    bhs own_resist_band
    add r0, r0, r0, lsl #2
    lsl r0, r0, #1
    sub r2, r2, #1
    b own_resist_scale
own_resist_band:
    bl own_band_update
    cmp r0, r1
    bne 0x80060cb4
    ldr r1, [r4, #8]
    cmp r0, r1
    beq 0x80060cb4
    mov r1, #1
    mov r0, #5
    bl 0x80006e4c
own_resist_ret:
    ldr r0, =0x805ab924
    ldr r0, [r0]
    cmp r0, #1
    moveq r0, #5
    streq r0, [r7, #80]
    b 0x80060cb4
own_resist_reset:
    mvn r0, #0
    str r0, [r4]
    str r0, [r4, #4]
    str r0, [r4, #8]
    b 0x80060cb4

@ Target of both INA calibration writers: select the main meter (0x82) first. r0 = register value.
own_cal:
    push {r0, lr}
    mov r0, #1
    bl 0x80004db4
    pop {r0, lr}
    b 0x80004f20

@ Replaces 'bl 0x8000299c' at the two mode-selection sites: entering the diode test switches Highspeed on (state + button).
own_default:
    push {r4, lr}
    bl 0x8000299c
    ldr r4, =0x805abefc
    ldrb r0, [r4]
    cmp r0, #3
    popne {r4, pc}
    mov r0, #1
    strb r0, [r4, #2]
    ldr r0, =0x00fa7700
    bl 0x80024ca4
    mov r1, r0
    ldr r0, =0x805ac098
    ldr r0, [r0, #0x2e8]
    mov r2, #0
    cmp r0, #0
    blne 0x8003a718
    pop {r4, pc}
