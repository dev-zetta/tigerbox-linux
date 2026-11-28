.syntax unified
.arm
.global _start

/* Run only from signed TigerBox U-Boot's `go` at 0x65bf0000. The caller must
 * have put a checked legacy uImage at 0x64000000 and FDT at 0x64800000.
 * Offsets match the backed-up Green1/Red1NC signed U-Boot binary. */
_start:
    push {r4-r8, lr}
    mov r7, lr
    ldr r0, =0x64000000
    ldr r1, [r0]
    ldr r2, =0x56190527
    cmp r1, r2
    bne bad_kernel
    ldr r0, =0x64800000
    ldr r1, [r0]
    ldr r2, =0xedfe0dd0
    cmp r1, r2
    bne bad_fdt

    sub sp, sp, #16
    adr r0, bootm_name
    str r0, [sp]
    adr r0, kernel_address
    str r0, [sp, #4]
    adr r0, no_initrd
    str r0, [sp, #8]
    adr r0, dtb_address
    str r0, [sp, #12]
    ldr r0, =0x3e0ac
    add r0, r7, r0
    mov r1, #0
    mov r2, #4
    mov r3, sp
    add r4, r7, #0x74
    blx r4
    add sp, sp, #16
    mov r0, #15
    pop {r4-r8, pc}

bad_kernel:
    mov r0, #13
    pop {r4-r8, pc}
bad_fdt:
    mov r0, #14
    pop {r4-r8, pc}

.align 2
bootm_name:     .asciz "bootm"
kernel_address: .asciz "0x64000000"
no_initrd:      .asciz "-"
dtb_address:    .asciz "0x64800000"
