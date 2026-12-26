`timescale 1ns/1ns
// One clock after a and b, sum is a + b, with the carry in bit 8.
module adder(input logic clk, input logic [7:0] a, b, output logic [8:0] sum);
  always_ff @(posedge clk) sum <= a + b;
endmodule
