.syntax unified
.arm
.global _start

/* Fastboot stages this at 0x65bf0000. The next FDT at 0x65bf1000 starts
 * with a safe `fastboot` preboot property. If the installed resource FDT is
 * found, replace that property with `go 0x<stage address>;fastboot`. */
.ifndef EXPECTED_SIZE_WORD
.error "EXPECTED_SIZE_WORD must be provided by the builder"
.endif

_start:
    push {r4-r8, lr}
    ldr r4, =0x64000000
    ldr r5, =0x65bf0000
    ldr r6, =0xedfe0dd0
    ldr r7, =EXPECTED_SIZE_WORD
    ldr r8, =0xe92d41f0
1:
    cmp r4, r5
    bhs 3f
    ldr r0, [r4]
    cmp r0, r6
    bne 2f
    ldr r0, [r4, #4]
    cmp r0, r7
    bne 2f
    ldr r0, [r4, #0xdc]
    cmp r0, r8
    beq 4f
2:
    add r4, r4, #4
    b 1b
3:
    mov r0, #1
    pop {r4-r8, pc}
4:
    add r4, r4, #0xdc
    ldr r8, =0x65bf1058
    adr r0, command_template
    mov r1, #23
5:
    ldrb r2, [r0], #1
    strb r2, [r8], #1
    subs r1, r1, #1
    bne 5b
    ldr r8, =0x65bf105d
    mov r1, #28
6:
    mov r2, r4, lsr r1
    and r2, r2, #15
    cmp r2, #9
    addls r2, r2, #48
    addhi r2, r2, #87
    strb r2, [r8], #1
    subs r1, r1, #4
    bpl 6b
    mov r0, #0
    pop {r4-r8, pc}

command_template:
    .asciz "go 0xFFFFFFFF;fastboot"
