// Branching MLIR fixture — tests CFG extraction
// Tests: cf.cond_br, basic blocks, multiple successors

module {
  func.func @factorial(%n: i32) -> i32 {
    %c1 = arith.constant 1 : i32
    %cond = arith.cmpi sle, %n, %c1 : i32
    cf.cond_br %cond, ^base, ^recurse

  ^base:
    return %c1 : i32

  ^recurse:
    %n1 = arith.subi %n, %c1 : i32
    %r = func.call @factorial(%n1) : (i32) -> i32
    %result = arith.muli %n, %r : i32
    return %result : i32
  }
}
