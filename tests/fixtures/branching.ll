; Branching LLVM IR fixture — tests CFG extraction
; Tests: conditional branches, multiple basic blocks

define i32 @factorial(i32 %n) {
entry:
  %cond = icmp sle i32 %n, 1
  br i1 %cond, label %base, label %recurse

base:
  ret i32 1

recurse:
  %n1 = sub i32 %n, 1
  %r = call i32 @factorial(i32 %n1)
  %result = mul i32 %n, %r
  ret i32 %result
}

define i32 @loop_sum(i32 %n) {
entry:
  br label %loop

loop:
  %i = phi i32 [ 0, %entry ], [ %i_next, %loop ]
  %sum = phi i32 [ 0, %entry ], [ %sum_next, %loop ]
  %sum_next = add i32 %sum, %i
  %i_next = add i32 %i, 1
  %done = icmp eq i32 %i_next, %n
  br i1 %done, label %exit, label %loop

exit:
  ret i32 %sum_next
}
