.syntax unified
.arm
.global _start

/* Signed U-Boot stages this code at 0x65bf0000. Its loaded control FDT may
 * be anywhere in the RK3128's 512 MiB DRAM, with changed header size or
 * shifted /chosen properties. Identify it by magic, plausible size, and
 * the first two words of our embedded stage in the first 16 KiB of the FDT. */
_start:
    push {r4-r8, lr}
    ldr r4, =0x60000000
    ldr r5, =0x7fffc000
    ldr r6, =0xedfe0dd0
    ldr r7, =0xe92d41f0
    ldr r8, =0xe1a0700e
1:
    cmp r4, r5
    bhs 3f
    ldr r0, [r4]
    cmp r0, r6
    bne 2f
    ldr r0, [r4, #4]
    rev r0, r0
    ldr r1, =0x1000
    cmp r0, r1
    blo 2f
    ldr r1, =0x100000
    cmp r0, r1
    bhi 2f
    add r3, r4, #0x40
    ldr r2, =0x4000
    add r2, r4, r2
6:
    cmp r3, r2
    bhs 2f
    ldr r0, [r3]
    cmp r0, r7
    bne 7f
    ldr r0, [r3, #4]
    cmp r0, r8
    beq 4f
7:
    add r3, r3, #4
    b 6b
2:
    add r4, r4, #4
    b 1b
3:
    mov r0, #1
    pop {r4-r8, pc}
4:
    ldr r8, =0x65bf106d
    mov r1, #28
5:
    mov r2, r4, lsr r1
    and r2, r2, #15
    cmp r2, #9
    addls r2, r2, #48
    addhi r2, r2, #87
    strb r2, [r8], #1
    subs r1, r1, #4
    bpl 5b
    mov r0, #0
    pop {r4-r8, pc}
