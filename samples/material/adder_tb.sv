`timescale 1ns/1ns
interface bus(input logic clk);
  logic [7:0] a, b;
  logic [8:0] sum;
endinterface

package adder_test;
  import uvm_pkg::*;
  `include "uvm_macros.svh"

  // Writes each report of UVM and each item as a line of JSON. UVM and the simulator stay as they are.
  class recorder extends uvm_report_catcher;
    int file;
    function new(string name = "recorder");
      super.new(name);
      file = $fopen("adder.jsonl", "w");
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
      $fdisplay(file, "{\"k\":\"message\",\"t\":%0t,\"s\":\"%s\",\"id\":%s,\"x\":%s,\"m\":%s,\"f\":%s,\"l\":%0d}", $time, severity.name(),
                text(get_id()), text(get_client().get_full_name()), text(get_message()), text(get_fname()), get_line());
      return THROW;
    endfunction
    function void item(time from, logic [7:0] a, b, logic [8:0] sum);
      $fdisplay(file, "{\"k\":\"item\",\"t0\":%0t,\"t1\":%0t,\"a\":\"%h\",\"b\":\"%h\",\"sum\":\"%h\"}", from, $time, a, b, sum);
    endfunction
  endclass
  recorder log;

  class item extends uvm_sequence_item;
    `uvm_object_utils(item)
    logic [7:0] a, b;
    logic [8:0] sum;
    function new(string name = "item"); super.new(name); endfunction
  endclass

  class items extends uvm_sequence #(item);
    `uvm_object_utils(items)
    logic [15:0] pairs[4] = '{16'h0102, 16'h7f01, 16'hf020, 16'hffff};
    function new(string name = "items"); super.new(name); endfunction
    task body();
      foreach (pairs[i]) begin
        req = item::type_id::create("req");
        start_item(req);
        {req.a, req.b} = pairs[i];
        finish_item(req);
      end
    endtask
  endclass

  // Drives an item at one falling edge of clk, and reads its sum at the next.
  class driver extends uvm_driver #(item);
    `uvm_component_utils(driver)
    virtual bus v;
    uvm_analysis_port #(item) done;
    function new(string name, uvm_component parent); super.new(name, parent); done = new("done", this); endfunction
    task run_phase(uvm_phase phase);
      time from;
      forever begin
        seq_item_port.get_next_item(req);
        @(negedge v.clk);
        {v.a, v.b} = {req.a, req.b};
        from = $time;
        @(negedge v.clk);
        req.sum = v.sum;
        log.item(from, req.a, req.b, req.sum);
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
      if (t.sum !== expected) begin
        wrong++;
        `uvm_error("SCB", $sformatf("%h + %h: expected %h, got %h", t.a, t.b, expected, t.sum))
      end
    endfunction
    // Without this, a run that compared nothing would look like one without a fault.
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
  import adder_test::*;
  logic clk = 0;
  always #5 clk = ~clk;
  bus v(clk);
  adder dut(.clk, .a(v.a), .b(v.b), .sum(v.sum));
  initial begin
    $dumpfile("adder.vcd");
    $dumpvars(0, tb);
    log = new();
    uvm_report_cb::add(null, log);
    uvm_config_db#(virtual bus)::set(null, "*", "bus", v);
    run_test("test");
  end
endmodule
