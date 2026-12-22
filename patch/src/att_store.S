    .text
    .arch armv8-a
    .type att_store_mt6789, %function
// Replacement for att_store_mt6789 (.text+0xaa0, original size 652).
// ABI: x0=dev, x1=attr, x2=user buffer, x3=count. Returns count or -EINVAL.
// Sysfs levels: "0" disables torch; "1".."12" index mt6370_torch[1..12]
// (30,45,60,85,100,120,160,210,260,320,380,410 mA). Index 0 (15 mA) is
// reachable only via the ioctl duty path because sysfs "0" must stay off.
att_store_mt6789:
    paciasp
    str x30, [x18], #8

    // Bounded copy into node_one_buf (.data+0x138, 20 bytes): max 19 + NUL.
    adrp x8, .data+0x138
    add  x8, x8, #:lo12:.data+0x138
    mov  x9, x8
    mov  x10, #19
    cmp  x3, x10
    csel x10, x3, x10, ls
    cbz  x10, .Lcopy_done
.Lcopy:
    ldrb w11, [x2], #1
    strb w11, [x9], #1
    cbz  w11, .Lcopy_done
    subs x10, x10, #1
    b.ne .Lcopy
.Lcopy_done:
    strb wzr, [x9]

    // Parse decimal 0..12 with optional trailing whitespace.
    ldrb w0, [x8]
    sub  w1, w0, #'0'
    cmp  w1, #9
    b.hi .Lerr
    mov  w5, #0
    mov  w4, #10
.Ldigit:
    madd w5, w5, w4, w1
    cmp  w5, #12
    b.hi .Lerr
    ldrb w0, [x8, #1]!
    sub  w1, w0, #'0'
    cmp  w1, #9
    b.ls .Ldigit
.Lfinish:
    cbz  w0, .Lok
    cmp  w0, #0x20
    b.hi .Lerr
.Ltrail:
    ldrb w0, [x8, #1]!
    cbz  w0, .Lok
    cmp  w0, #0x20
    b.ls .Ltrail
    b    .Lerr
.Lok:
    // Preserve count across helper calls (x3 is caller-saved).
    str  x3, [sp, #-16]!
    cbz  w5, .Loff
    // level 1..12 -> mt6370_torch[level] via base .rodata+0xb78.
    mov  w0, #1
    adrp x8, .rodata+0xb78
    add  x8, x8, #:lo12:.rodata+0xb78
    ldr  w1, [x8, x5, lsl #2]
    .word 0x94000000 | (((0x3b0 - (0xaa0 + (. - att_store_mt6789))) >> 2) & 0x03ffffff)
    mov  w1, #1
    b    .Lenable
.Loff:
    mov  w1, #0
.Lenable:
    // enable wrapper args: w0=LED id 1, w1=on/off, w2=decouple 0.
    mov  w0, #1
    mov  w2, #0
    .word 0x94000000 | (((0x438 - (0xaa0 + (. - att_store_mt6789))) >> 2) & 0x03ffffff)
    ldr  x0, [sp], #16
    b    .Lepi
.Lerr:
    mov  x0, #-22
.Lepi:
    ldr  x30, [x18, #-8]!
    autiasp
    ret
    .size att_store_mt6789, .-att_store_mt6789
