.syntax unified
.arm
.global _start

/* RAM-only diagnostic. U-Boot's `go` calls this at 0x65bf0000. Locate the
 * installed control FDT below the Fastboot download buffer, then tail-call
 * its embedded loader while preserving the original U-Boot return address. */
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
    add r0, r4, #0xdc
    pop {r4-r8, lr}
    bx r0
