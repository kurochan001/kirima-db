`timescale 1ns/1ns
module dut(input logic clk); logic [7:0] r = 0; wire [7:0] n; wire m; assign n = r; assign m = r[0]; always @(posedge clk) r <= r + 8'd1; endmodule
module tb;
  logic clk = 0; dut d(clk);
  always #5 clk = ~clk;
  initial begin
    #22 force d.n[3:0] = 4'b1010; #20 release d.n[3:0]; #3 force d.n[7] = 1'b1; #5 release d.n[7]; #2 force {d.n[1:0], d.m} = 3'b101; #6 release {d.n[1:0], d.m}; #20 $finish;
  end
endmodule
