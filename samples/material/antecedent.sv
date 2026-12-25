`timescale 1ns/1ns
// The antecedent matches twice in one attempt. The start of the attempt does not say which req had no ack.
module tb;
  logic clk = 0, start = 0, req = 0, ack = 0;
  always #5 clk = ~clk;
  a_ack: assert property (@(posedge clk) start ##[1:4] req |=> ##[0:1] ack);
  initial begin
    @(negedge clk) start = 1;
    @(negedge clk) start = 0; req = 1;
    @(negedge clk) req = 0; ack = 1;
    @(negedge clk) ack = 0; req = 1;
    repeat (4) @(negedge clk) req = 0;
    start = 1;
    @(negedge clk) start = 0; req = 1;
    @(negedge clk) req = 0; ack = 1;
    repeat (5) @(negedge clk) ack = 0;
    $finish;
  end
endmodule
