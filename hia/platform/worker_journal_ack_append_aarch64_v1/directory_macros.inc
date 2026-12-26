.macro WJL_CONST reg,value
 movz \reg,#((\value)&0xffff)
 movk \reg,#(((\value)>>16)&0xffff),lsl #16
 movk \reg,#(((\value)>>32)&0xffff),lsl #32
 movk \reg,#(((\value)>>48)&0xffff),lsl #48
.endm
.macro WJL_SAVE size
 sub sp,sp,#(96+\size)
 stp x19,x20,[sp,#(\size+0)]
 stp x21,x22,[sp,#(\size+16)]
 stp x23,x24,[sp,#(\size+32)]
 stp x25,x26,[sp,#(\size+48)]
 stp x27,x28,[sp,#(\size+64)]
 stp x29,x30,[sp,#(\size+80)]
.endm
.macro WJL_RESTORE size
 ldp x19,x20,[sp,#(\size+0)]
 ldp x21,x22,[sp,#(\size+16)]
 ldp x23,x24,[sp,#(\size+32)]
 ldp x25,x26,[sp,#(\size+48)]
 ldp x27,x28,[sp,#(\size+64)]
 ldp x29,x30,[sp,#(\size+80)]
 add sp,sp,#(96+\size)
 ret
.endm
