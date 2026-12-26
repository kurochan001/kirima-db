`timescale 1ns/1ps
// The scoreboard of this test reports a wrong sum with the table of the item, which takes several lines in the printed log.
interface bus(input logic clk);
  logic [7:0] a, b;
  logic [8:0] sum;
endinterface

package printed_test;
  import uvm_pkg::*;
  `include "uvm_macros.svh"

  // Writes each report of UVM as a line of JSON, to compare the printed log with it.
  class recorder extends uvm_report_catcher;
    int file;
    function new(string name = "recorder");
      super.new(name);
      file = $fopen("printed.jsonl", "w");
    endfunction
    static function string text(string s);
      string out = "\"";
      foreach (s[i])
        if (s[i] < 32) out = {out, $sformatf("\\u00%h", s[i])};
        else if (s[i] inside {"\"", "\\"}) out = {out, "\\", s.substr(i, i)};
        else out = {out, s.substr(i, i)};
      return {out, "\""};
    endfunction
    function action_e catch();
      uvm_severity severity = uvm_severity'(get_severity());
      $fdisplay(file, "{\"t\":%0d,\"s\":\"%s\",\"id\":%s,\"x\":%s,\"c\":%s,\"m\":%s,\"f\":%s,\"l\":%0d}", $time, severity.name(), text(get_id()),
                text(get_client().get_full_name()), text(get_context()), text(get_message()), text(get_fname()), get_line());
      return THROW;
    endfunction
  endclass

  class item extends uvm_sequence_item;
    logic [7:0] a, b;
    logic [8:0] sum;
    `uvm_object_utils_begin(item)
      `uvm_field_int(a, UVM_DEFAULT)
      `uvm_field_int(b, UVM_DEFAULT)
      `uvm_field_int(sum, UVM_DEFAULT)
    `uvm_object_utils_end
    function new(string name = "item"); super.new(name); endfunction
  endclass

  class items extends uvm_sequence #(item);
    `uvm_object_utils(items)
    logic [15:0] pairs[3] = '{16'h0102, 16'h7f01, 16'hf020};
    function new(string name = "items"); super.new(name); endfunction
    task body();
      foreach (pairs[i]) begin
        req = item::type_id::create("req");
        start_item(req);
        {req.a, req.b} = pairs[i];
        finish_item(req);
      end
      `uvm_info("SEQ", $sformatf("%0d items sent", $size(pairs)), UVM_LOW)
    endtask
  endclass

  // Drives an item at one falling edge of clk, and reads its sum at the next.
  class driver extends uvm_driver #(item);
    `uvm_component_utils(driver)
    virtual bus v;
    uvm_analysis_port #(item) done;
    function new(string name, uvm_component parent); super.new(name, parent); done = new("done", this); endfunction
    task run_phase(uvm_phase phase);
      forever begin
        seq_item_port.get_next_item(req);
        @(negedge v.clk);
        {v.a, v.b} = {req.a, req.b};
        @(negedge v.clk);
        req.sum = v.sum;
        done.write(req);
        seq_item_port.item_done();
      end
    endtask
  endclass

  class scoreboard extends uvm_subscriber #(item);
    `uvm_component_utils(scoreboard)
    int compared, wrong;
    function new(string name, uvm_component parent); super.new(name, parent); endfunction
    function void write(item t);
      logic [8:0] expected = t.a + t.b;
      compared++;
      if (t.sum === expected) `uvm_info("SCB", $sformatf("%h + %h is %h", t.a, t.b, t.sum), UVM_LOW)
      else begin
        wrong++;
        `uvm_error("SCB", $sformatf("the sum should be %h\n%s", expected, t.sprint()))
      end
    endfunction
    function void report_phase(uvm_phase phase);
      `uvm_info("SCB", $sformatf("%0d sums compared, %0d wrong", compared, wrong), UVM_LOW)
    endfunction
  endclass

  class test extends uvm_test;
    `uvm_component_utils(test)
    uvm_sequencer #(item) sqr;
    driver drv;
    scoreboard scb;
    function new(string name, uvm_component parent); super.new(name, parent); endfunction
    function void build_phase(uvm_phase phase);
      sqr = new("sqr", this);
      drv = driver::type_id::create("drv", this);
      scb = scoreboard::type_id::create("scb", this);
      if (!uvm_config_db#(virtual bus)::get(this, "", "bus", drv.v)) `uvm_fatal("BUS", "no bus")
    endfunction
    function void connect_phase(uvm_phase phase);
      drv.seq_item_port.connect(sqr.seq_item_export);
      drv.done.connect(scb.analysis_export);
    endfunction
    task run_phase(uvm_phase phase);
      items s = items::type_id::create("s");
      phase.raise_objection(this);
      s.start(sqr);
      phase.drop_objection(this);
    endtask
  endclass
endpackage

module tb;
  import uvm_pkg::*;
  import printed_test::*;
  recorder log;
  logic clk = 0;
  always #5 clk = ~clk;
  bus v(clk);
  adder dut(.clk, .a(v.a), .b(v.b), .sum(v.sum));
  initial begin
    $timeformat(-9, 3, "", 0);  // UVM prints a time by it, and the unit is nowhere in the log
    log = new();
    uvm_report_cb::add(null, log);
    uvm_config_db#(virtual bus)::set(null, "*", "bus", v);
    run_test("test");
  end
  initial begin
    #1;
    if ($isunknown(v.sum)) $warning("the adder has no reset, so its first sum is not known");
  end
endmodule
