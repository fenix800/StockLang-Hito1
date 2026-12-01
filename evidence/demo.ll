; ModuleID = 'StockLang'
source_filename = "<string>"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-unknown-linux-gnu"

@.fmt.lapiz = private constant [12 x i8] c"lapiz = %d\0A\00"
@.fmt.cuaderno = private constant [15 x i8] c"cuaderno = %d\0A\00"

define i32 @main() {
entry:
  %stock.lapiz = alloca i32, align 4
  store i32 10, ptr %stock.lapiz, align 4
  %stock.cuaderno = alloca i32, align 4
  store i32 5, ptr %stock.cuaderno, align 4
  %t3 = mul i32 2, 3
  %t4 = load i32, ptr %stock.lapiz, align 4
  %t5 = add i32 %t4, %t3
  store i32 %t5, ptr %stock.lapiz, align 4
  %t7 = load i32, ptr %stock.cuaderno, align 4
  %t8 = sub i32 %t7, 2
  store i32 %t8, ptr %stock.cuaderno, align 4
  %t9 = load i32, ptr %stock.lapiz, align 4
  %t11 = icmp slt i32 %t9, 15
  br i1 %t11, label %si.L1, label %L1

si.L1:                                            ; preds = %entry
  %t13 = load i32, ptr %stock.lapiz, align 4
  %t14 = add i32 %t13, 10
  store i32 %t14, ptr %stock.lapiz, align 4
  br label %L2

L1:                                               ; preds = %entry
  %t16 = load i32, ptr %stock.lapiz, align 4
  %t17 = sub i32 %t16, 1
  store i32 %t17, ptr %stock.lapiz, align 4
  br label %L2

L2:                                               ; preds = %L1, %si.L1
  %t18 = load i32, ptr %stock.cuaderno, align 4
  %t20 = icmp eq i32 %t18, 0
  br i1 %t20, label %si.L3, label %L3

si.L3:                                            ; preds = %L2
  %t22 = load i32, ptr %stock.cuaderno, align 4
  %t23 = add i32 %t22, 5
  store i32 %t23, ptr %stock.cuaderno, align 4
  br label %L4

L3:                                               ; preds = %L2
  %t24 = load i32, ptr %stock.cuaderno, align 4
  %t26 = add i32 %t24, 2
  store i32 %t26, ptr %stock.cuaderno, align 4
  br label %L4

L4:                                               ; preds = %L3, %si.L3
  %.161 = bitcast ptr @.fmt.lapiz to ptr
  %.17 = load i32, ptr %stock.lapiz, align 4
  %.18 = call i32 (ptr, ...) @printf(ptr %.161, i32 %.17)
  %.192 = bitcast ptr @.fmt.cuaderno to ptr
  %.20 = load i32, ptr %stock.cuaderno, align 4
  %.21 = call i32 (ptr, ...) @printf(ptr %.192, i32 %.20)
  ret i32 0
}

declare i32 @printf(ptr, ...)
