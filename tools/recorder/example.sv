// Copyright (c) 2026 The kirima-db Authors
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
module tb;
  timeunit 1ns; timeprecision 1ns;
  bit clk, req, ack;
  always #5 clk = !clk;
  response: assert property (@(posedge clk) req |=> ack);
  initial begin
    #2 req=1;
    #5 force ack=0;
    #10 release ack;
    #1 ack=1;
    #12 $finish;
  end
endmodule
