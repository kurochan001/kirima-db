`timescale 1ns/1ns
module arb(input logic clk, rst_n, req, output logic gnt);
  logic [1:0] w;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin w <= 0; gnt <= 0; end
    else if (req && !gnt) begin w <= w + 2'd1; gnt <= (w == 2'd1); end
    else begin w <= 0; gnt <= 0; end
endmodule
module tb;
  logic clk = 0, rst_n = 0, req = 0, gnt;
  always #5 clk = ~clk;
  arb dut(.*);
  a_gnt: assert property (@(posedge clk) disable iff (!rst_n) $rose(req) |-> ##[1:4] gnt)
    else $error("no grant");
  initial begin
    #22 rst_n = 1;
    repeat (20) begin
      @(negedge clk) req = 1;
      wait (gnt === 1'b1);
      @(negedge clk) req = 0;
      repeat (2) @(negedge clk);
    end
    $finish;
  end
  initial begin
    #300 force dut.gnt = 1'b0;
    #80  release dut.gnt;
  end
endmodule
