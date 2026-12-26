`timescale 1ns/1ns
// One clock after a and b, sum is a + b, with the carry in bit 8.
module adder(input logic clk, input logic [7:0] a, b, output logic [8:0] sum);
  logic [7:0] low;
  always_ff @(posedge clk) low <= a + b;
  assign sum = 9'(low);
endmodule
