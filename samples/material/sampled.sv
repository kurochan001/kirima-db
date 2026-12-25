`timescale 1ns/1ns
module dut(input logic clk, output logic [7:0] n); initial n = 0; always @(posedge clk) n <= n + 8'd1; endmodule
module tb;
  logic clk = 0, q = 0, r = 0; logic [7:0] n; dut d(.*);
  always #5 clk = ~clk;
  global clocking gc @(posedge clk); endclocking
  always @(posedge clk) q <= ~q;
  a_q:      assert property (@(posedge clk) q);
  a_future: assert property (@(posedge clk) $future_gclk(q) != q);
  initial begin
    #22 force d.n = 8'hA5; #20 release d.n; #20 $finish;
  end
endmodule
