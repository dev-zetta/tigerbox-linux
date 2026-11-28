.syntax unified
.arm
.global _start

/* Fastboot loads this and one data chunk at 0x65bf0000. `go` copies its
 * payload into the same low DRAM locations used by the proven eMMC loader. */
.ifndef DESTINATION
.error "DESTINATION must be defined"
.endif
.ifndef WORD_COUNT
.error "WORD_COUNT must be defined"
.endif

_start:
    push {r4-r6, lr}
    ldr r4, =0x65bf0100
    ldr r5, =DESTINATION
    ldr r6, =WORD_COUNT
1:
    ldr r0, [r4], #4
    str r0, [r5], #4
    subs r6, r6, #1
    bne 1b
    dsb sy
    mov r0, #0
    pop {r4-r6, pc}
