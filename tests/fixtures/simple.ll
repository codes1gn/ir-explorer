; Simple LLVM IR fixture
; Tests: function parsing, basic instructions

define i32 @add(i32 %a, i32 %b) {
entry:
  %0 = add i32 %a, %b
  ret i32 %0
}

define i32 @mul(i32 %a, i32 %b) {
entry:
  %0 = mul i32 %a, %b
  ret i32 %0
}

define void @memcopy(i32* %src, i32* %dst, i32 %n) {
entry:
  %0 = load i32, i32* %src
  store i32 %0, i32* %dst
  ret void
}
