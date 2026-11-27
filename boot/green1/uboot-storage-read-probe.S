.syntax unified
.arm
.global _start
.ifndef READ_LBA
.equ READ_LBA, 64
.endif

/* do_go_exec returns to its BLX at link address 0x60013080; StorageReadLba is at 0x6000fdc4. */
_start:
    push {r4-r8, lr}
    ldr r4, =0x32bc
    sub r4, lr, r4
    ldr r0, =READ_LBA
    ldr r1, =0x65e00000
    ldr r3, =0xdeadbeef
    str r3, [r1]
    mov r2, #1
    blx r4
    cmp r0, #0
    bne 1f
    ldr r1, =0x65e00000
    ldr r4, [r1]
    ldr r8, =0x65bf1058
    mov r1, #28
2:  mov r2, r4, lsr r1
    and r2, r2, #15
    cmp r2, #9
    addls r2, r2, #48
    addhi r2, r2, #87
    strb r2, [r8], #1
    subs r1, r1, #4
    bpl 2b
    mov r0, #0
    pop {r4-r8, pc}
1:  ldr r8, =0x65bf1058
    ldr r1, =0x46544552
    str r1, [r8]
    ldr r1, =0x214c4941
    str r1, [r8, #4]
    mov r0, #1
    pop {r4-r8, pc}
