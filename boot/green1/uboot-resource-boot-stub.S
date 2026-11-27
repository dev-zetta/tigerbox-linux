.syntax unified
.arm
.global _start

/* The signed Green1 U-Boot invokes this entry through `go`. LR is the relocated
 * return address of its BLX at link address 0x60013080. The function offsets
 * below were extracted from Green1's exact backed-up signed U-Boot binary. */
.ifndef KERNEL_LBA
.equ KERNEL_LBA, 0
.endif
.ifndef DTB_LBA
.equ DTB_LBA, 0
.endif
.ifndef KERNEL_SECTORS
.equ KERNEL_SECTORS, 0
.endif
.ifndef DTB_SECTORS
.equ DTB_SECTORS, 0
.endif
.ifndef DTB_LOAD_ADDRESS
.equ DTB_LOAD_ADDRESS, 0x64300000
.endif

_start:
    push {r4-r8, lr}
    mov r7, lr
    ldr r4, =0x32bc
    sub r4, r7, r4                 /* StorageReadLba */

    ldr r0, kernel_lba_word
    ldr r1, =0x64000000           /* uImage in unused low DRAM */
    ldr r2, =KERNEL_SECTORS
    blx r4
    cmp r0, #0
    bne kernel_read_error

    ldr r0, dtb_lba_word
    ldr r1, =DTB_LOAD_ADDRESS     /* separate DTB buffer */
    ldr r2, =DTB_SECTORS
    blx r4
    cmp r0, #0
    bne dtb_read_error

    ldr r0, =0x64000000
    ldr r1, [r0]
    ldr r2, =0x56190527           /* U-Boot legacy image magic, little endian */
    cmp r1, r2
    bne kernel_magic_error
    ldr r0, =DTB_LOAD_ADDRESS
    ldr r1, [r0]
    ldr r2, =0xedfe0dd0           /* FDT magic, little endian */
    cmp r1, r2
    bne dtb_magic_error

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
    add r0, r7, r0                 /* bootm command table entry */
    mov r1, #0
    mov r2, #4
    mov r3, sp
    add r4, r7, #0x74             /* do_bootm */
    blx r4
    add sp, sp, #16
    mov r0, #15                   /* do_bootm unexpectedly returned */
    pop {r4-r8, pc}

kernel_read_error:
    mov r0, #11
    pop {r4-r8, pc}
dtb_read_error:
    mov r0, #12
    pop {r4-r8, pc}
kernel_magic_error:
    mov r0, #13
    pop {r4-r8, pc}
dtb_magic_error:
    mov r0, #14
    pop {r4-r8, pc}

.align 2
bootm_name:     .asciz "bootm"
kernel_address: .asciz "0x64000000"
no_initrd:      .asciz "-"
.if DTB_LOAD_ADDRESS == 0x64800000
dtb_address:    .asciz "0x64800000"
.else
dtb_address:    .asciz "0x64300000"
.endif
.align 2
kernel_lba_word: .word KERNEL_LBA
dtb_lba_word:    .word DTB_LBA
