.syntax unified
.arm
.global _start
.ifndef EXPECTED_SIZE_WORD
.equ EXPECTED_SIZE_WORD, 0x36420100
.endif

/* Fastboot stages this code at 0x65bf0000. Preserve U-Boot's r9 global-data pointer. */
_start:
    push {r4-r8, lr}
    ldr r4, =0x64000000
    ldr r5, =0x65bf0000
    ldr r6, =0xedfe0dd0
    ldr r7, =EXPECTED_SIZE_WORD
    ldr r8, =0x65bf1058

1:  cmp r4, r5
    bhs 3f
    ldr r0, [r4]
    cmp r0, r6
    bne 2f
    ldr r0, [r4, #4]
    cmp r0, r7
    beq 4f
2:  add r4, r4, #4
    b 1b

3:  mov r0, #1
    pop {r4-r8, pc}

/* Write the found address as eight ASCII hex digits in the staged DTB. */
4:  mov r1, #28
5:  mov r2, r4, lsr r1
    and r2, r2, #15
    cmp r2, #9
    addls r2, r2, #48
    addhi r2, r2, #87
    strb r2, [r8], #1
    subs r1, r1, #4
    bpl 5b
    mov r0, #0
    pop {r4-r8, pc}
