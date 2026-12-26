`timescale 1ns/1ns
// Random sums, without UVM. A sum with a carry comes with some of the seeds only.
module tb;
  logic clk = 0;
  logic [7:0] a = 0, b = 0;
  logic [8:0] sum;
  adder dut (.*);
  always #5 clk = ~clk;

  initial begin
    repeat (3) begin
      @(negedge clk);
      a = 8'($urandom_range(0, 170));
      b = 8'($urandom_range(0, 170));
      @(negedge clk);
      if (sum != 9'(a) + 9'(b)) $error("%h + %h: expected %h, got %h", a, b, 9'(a) + 9'(b), sum);
    end
    $display("3 sums compared");
    $finish;
  end
endmodule
