// Copyright (c) 2026 The kirima-db Authors
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

// The second reader of a run database (docs/spec/FORMAT.md), to find where the text of the
// format can be read in two ways. It prints the same lines as kirima-db read, whose program
// is src/kirima_db/reader.py. It reads folders only, and needs zlib.
//
//   c++ -std=c++20 -O2 ksdb_dump.cpp -lz -o ksdb_dump
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <vector>
#include <zlib.h>

namespace fs = std::filesystem;
using std::string;
using std::string_view;

// ---- JSON ---------------------------------------------------------------------------------
struct Bad {};
struct Json {
    enum Kind { Null, Bool, Num, Str, List, Dict } kind = Null;
    bool flag = false;
    string text;  // the value of a string, or the spelling of a number
    std::vector<Json> list;
    std::map<string, Json, std::less<>> dict;  // by the bytes of the name, which may hold a zero
    const Json* get(string_view name) const {
        if (kind != Dict) return nullptr;
        const auto at = dict.find(name);
        return at == dict.end() ? nullptr : &at->second;
    }
};

bool utf8(string_view s) {
    for (std::size_t i = 0; i < s.size();) {
        const unsigned char c = s[i];
        const int more = c < 0x80 ? 0 : c >= 0xC2 && c < 0xE0 ? 1 : c >= 0xE0 && c < 0xF0 ? 2 : c >= 0xF0 && c < 0xF5 ? 3 : -1;
        if (more < 0 || i + more >= s.size() + (more == 0)) return false;
        unsigned code = more == 0 ? c : c & (0x3F >> more);
        for (int k = 1; k <= more; ++k) {
            const unsigned char d = s[i + k];
            if ((d & 0xC0) != 0x80) return false;
            code = code << 6 | (d & 0x3F);
        }
        if ((more == 2 && code < 0x800) || (more == 3 && (code < 0x10000 || code > 0x10FFFF)) || (code >= 0xD800 && code < 0xE000))
            return false;
        i += more + 1;
    }
    return true;
}

class Parser {
public:
    explicit Parser(string_view s) : s_(s) {}
    Json all() {
        if (!utf8(s_)) throw Bad{};
        Json v = value(0);
        space();
        if (i_ != s_.size()) throw Bad{};
        return v;
    }

private:
    string_view s_;
    std::size_t i_ = 0;

    void space() {
        while (i_ < s_.size() && (s_[i_] == ' ' || s_[i_] == '\t' || s_[i_] == '\n' || s_[i_] == '\r')) ++i_;
    }
    char peek() const { return i_ < s_.size() ? s_[i_] : '\0'; }
    void word(string_view w) {
        if (s_.substr(i_, w.size()) != w) throw Bad{};
        i_ += w.size();
    }
    unsigned hex4() {
        unsigned v = 0;
        for (int k = 0; k < 4; ++k, ++i_) {
            const char c = peek();
            if (c >= '0' && c <= '9') v = v * 16 + (c - '0');
            else if (c >= 'a' && c <= 'f') v = v * 16 + (c - 'a' + 10);
            else if (c >= 'A' && c <= 'F') v = v * 16 + (c - 'A' + 10);
            else throw Bad{};
        }
        return v;
    }
    static void put(string& out, unsigned c) {
        if (c < 0x80) out += char(c);
        else if (c < 0x800) (out += char(0xC0 | c >> 6)) += char(0x80 | (c & 0x3F));
        else if (c < 0x10000) ((out += char(0xE0 | c >> 12)) += char(0x80 | (c >> 6 & 0x3F))) += char(0x80 | (c & 0x3F));
        else (((out += char(0xF0 | c >> 18)) += char(0x80 | (c >> 12 & 0x3F))) += char(0x80 | (c >> 6 & 0x3F))) += char(0x80 | (c & 0x3F));
    }
    string str() {
        string out;
        ++i_;
        for (;;) {
            if (i_ >= s_.size() || static_cast<unsigned char>(s_[i_]) < 0x20) throw Bad{};
            const char c = s_[i_++];
            if (c == '"') return out;
            if (c != '\\') { out += c; continue; }
            switch (i_ < s_.size() ? s_[i_++] : '\0') {
                case '"': out += '"'; break;
                case '\\': out += '\\'; break;
                case '/': out += '/'; break;
                case 'b': out += '\b'; break;
                case 'f': out += '\f'; break;
                case 'n': out += '\n'; break;
                case 'r': out += '\r'; break;
                case 't': out += '\t'; break;
                case 'u': {
                    unsigned v = hex4();
                    if (v >= 0xDC00 && v < 0xE000) throw Bad{};
                    if (v >= 0xD800 && v < 0xDC00) {
                        word("\\u");
                        const unsigned low = hex4();
                        if (low < 0xDC00 || low >= 0xE000) throw Bad{};
                        v = 0x10000 + ((v - 0xD800) << 10) + (low - 0xDC00);
                    }
                    put(out, v);
                    break;
                }
                default: throw Bad{};
            }
        }
    }
    bool digits() {
        const std::size_t from = i_;
        while (peek() >= '0' && peek() <= '9') ++i_;
        return i_ > from;
    }
    Json number() {
        const std::size_t from = i_;
        if (peek() == '-') ++i_;
        if (peek() == '0') ++i_;
        else if (!digits()) throw Bad{};
        if (peek() == '.') { ++i_; if (!digits()) throw Bad{}; }
        if (peek() == 'e' || peek() == 'E') {
            ++i_;
            if (peek() == '+' || peek() == '-') ++i_;
            if (!digits()) throw Bad{};
        }
        Json v;
        v.kind = Json::Num;
        v.text = string(s_.substr(from, i_ - from));
        if (!std::isfinite(std::strtod(v.text.c_str(), nullptr))) throw Bad{};
        return v;
    }
    Json value(int depth) {
        space();
        Json v;
        const char c = peek();
        if (c == '"') { v.kind = Json::Str; v.text = str(); }
        else if (c == 't') { word("true"); v.kind = Json::Bool; v.flag = true; }
        else if (c == 'f') { word("false"); v.kind = Json::Bool; }
        else if (c == 'n') word("null");
        else if (c == '[' || c == '{') {
            if (depth >= 64) throw Bad{};
            const char close = c == '[' ? ']' : '}';
            v.kind = c == '[' ? Json::List : Json::Dict;
            ++i_;
            space();
            if (peek() == close) { ++i_; return v; }
            for (;;) {
                if (c == '[') v.list.push_back(value(depth + 1));
                else {
                    space();
                    if (peek() != '"') throw Bad{};
                    string name = str();
                    space();
                    if (peek() != ':') throw Bad{};
                    ++i_;
                    if (!v.dict.emplace(std::move(name), value(depth + 1)).second) throw Bad{};
                }
                space();
                if (peek() == close) { ++i_; return v; }
                if (peek() != ',') throw Bad{};
                ++i_;
            }
        } else return number();
        return v;
    }
};

string quoted(const string& s) {
    string out = "\"";
    for (const char c : s) {
        if (c == '"' || c == '\\') (out += '\\') += c;
        else if (static_cast<unsigned char>(c) < 0x20) {
            char b[8];
            std::snprintf(b, sizeof b, "\\u%04x", c);
            out += b;
        } else out += c;
    }
    return out + '"';
}
string shown(const string& file) {  // the name of a file, on one line, and also when it is not UTF-8
    const bool text = utf8(file);
    string out;
    for (const char c : file) {
        const unsigned char u = c;
        char b[8];
        std::snprintf(b, sizeof b, u < 0x20 ? "\\u%04x" : "\\x%02x", u);
        if (u < 0x20 || (u >= 0x80 && !text)) out += b;
        else out += c;
    }
    return out;
}
string spell(const Json& v) {
    string out;
    switch (v.kind) {
        case Json::Null: return "null";
        case Json::Bool: return v.flag ? "true" : "false";
        case Json::Num: return v.text;
        case Json::Str: return quoted(v.text);
        case Json::List:
            for (const auto& e : v.list) out += (out.empty() ? "" : ",") + spell(e);
            return "[" + out + "]";
        case Json::Dict:
            for (const auto& [k, e] : v.dict) out += (out.empty() ? "" : ",") + quoted(k) + ":" + spell(e);
            return "{" + out + "}";
    }
    return out;
}

// ---- values of the format ---------------------------------------------------------------
constexpr std::int64_t kBig = (std::int64_t(1) << 53) - 1;

std::optional<std::int64_t> integer(const Json* v, std::int64_t low = 0) {
    if (!v || v->kind != Json::Num || v->text.find_first_of(".eE") != string::npos) return {};
    if (v->text.size() > 17) return {};
    const std::int64_t n = std::strtoll(v->text.c_str(), nullptr, 10);
    if (n < low || n > kBig) return {};
    return n;
}
std::optional<std::uint64_t> ticks(const string& s) {
    if (s.empty() || s.size() > 20 || (s.size() > 1 && s[0] == '0')) return {};
    unsigned __int128 n = 0;
    for (const char c : s) {
        if (c < '0' || c > '9') return {};
        n = n * 10 + (c - '0');
    }
    if (n >> 64) return {};
    return std::uint64_t(n);
}
bool isStr(const Json* v) { return v && v->kind == Json::Str; }
bool word(const Json* v) { return isStr(v) && !v->text.empty(); }  // a string that is not empty
bool lower(char c) { return c >= 'a' && c <= 'z'; }
bool digit(char c) { return c >= '0' && c <= '9'; }
bool ident(const Json* v) {
    return word(v) && lower(v->text[0]) &&
           std::all_of(v->text.begin(), v->text.end(), [](char c) { return lower(c) || digit(c) || c == '_' || c == '-'; });
}
bool kindName(const Json* v) {
    if (!word(v)) return false;
    bool start = true;
    for (const char c : v->text) {
        if (start ? !lower(c) : !(lower(c) || digit(c) || c == '_' || c == '.')) return false;
        start = c == '.';
    }
    return !start;
}
bool digest(const Json* v) {
    return isStr(v) && v->text.size() == 64 &&
           std::all_of(v->text.begin(), v->text.end(), [](char c) { return digit(c) || (c >= 'a' && c <= 'f'); });
}
bool precision(const Json* v) {
    static const std::set<string> units{"s", "ms", "us", "ns", "ps", "fs"};
    if (!isStr(v)) return false;
    const std::size_t at = v->text.find_first_not_of("0123456789");
    if (at == string::npos) return false;
    const string n = v->text.substr(0, at);
    return (n == "1" || n == "10" || n == "100") && units.contains(v->text.substr(at));
}
std::vector<string> split(const string& s) {
    std::vector<string> out(1);
    for (const char c : s) {
        if (c == '/') out.emplace_back();
        else out.back() += c;
    }
    return out;
}
// The names in a pointer of RFC 6901, with ~1 for / and ~0 for ~ taken back. None when it is no such pointer.
std::optional<std::vector<string>> steps(const Json* v) {
    if (!isStr(v) || (!v->text.empty() && v->text[0] != '/')) return {};
    auto out = split(v->text);
    out.erase(out.begin());  // what stands before the first /
    for (auto& name : out)
        for (std::size_t at = 0; (at = name.find('~', at)) != string::npos; ++at) {
            const char c = at + 1 < name.size() ? name[at + 1] : ' ';
            if (c != '0' && c != '1') return {};
            name.replace(at, 2, c == '0' ? "~" : "/");
        }
    return out;
}
const Json* follow(const Json* v, const std::vector<string>& names) {
    for (const auto& name : names) {
        if (v && v->kind == Json::List) {
            const auto n = ticks(name);
            v = n && *n < v->list.size() ? &v->list[*n] : nullptr;
        } else v = v ? v->get(name) : nullptr;
    }
    return v;
}
bool goodPath(const string& s) {
    if (s.empty() || s.size() > 240) return false;
    for (const auto& part : split(s)) {
        if (part.empty() || part[0] == '.') return false;
        for (const char c : part)
            if (!(lower(c) || digit(c) || (c >= 'A' && c <= 'Z') || c == '.' || c == '_' || c == '-')) return false;
    }
    return true;
}
bool names(const Json* v) {
    return v && v->kind == Json::List && !v->list.empty() &&
           std::all_of(v->list.begin(), v->list.end(), [](const Json& e) { return word(&e); });
}
bool fileName(const Json* v) {  // of the sources, seen from their root
    if (!isStr(v) || v->text.starts_with('/')) return false;
    const auto parts = split(v->text);
    return std::find(parts.begin(), parts.end(), "..") == parts.end();
}
bool source(const Json* v) {
    return v && v->kind == Json::Dict && fileName(v->get("file")) && integer(v->get("line"), 1) &&
           (!v->get("column") || integer(v->get("column"), 1));
}
bool range(const Json* v) {
    return v && v->kind == Json::List && v->list.size() == 2 && integer(&v->list[0], -kBig) && integer(&v->list[1], -kBig);
}
// What `printed` of a message says: the last of its lines in a part. None when it is not of that form.
std::optional<std::pair<string, std::int64_t>> printedUpTo(const Json* v) {
    if (!v || !isStr(v->get("part"))) return {};
    const auto line = integer(v->get("line"), 1), lines = integer(v->get("lines"), 1);
    if (!line || !lines) return {};
    return std::pair{v->get("part")->text, *line + *lines - 1};
}
bool point(const Json* v) { return isStr(v) && (v->text == "sampled" || v->text == "end"); }
bool fits(const string& type, const Json& v) {
    if (type == "text") return isStr(&v);
    if (type == "int") return integer(&v, -kBig).has_value();
    if (type == "uint") return isStr(&v) && ticks(v.text);
    if (type == "number") return v.kind == Json::Num;
    if (type == "bool") return v.kind == Json::Bool;
    if (type == "bits") return word(&v) && v.text.find_first_not_of("01xz") == string::npos;
    return type == "json";
}

struct Moment {
    std::uint64_t whole = 0;  // ticks and samples
    double real = 0;          // seconds, quantity, and the first of superdense
    std::int64_t event = 0;
    auto operator<=>(const Moment&) const = default;
};
std::optional<Moment> moment(const string& axis, const Json* v) {
    if (!v) return {};
    if (axis == "ticks") {
        if (const auto n = isStr(v) ? ticks(v->text) : std::nullopt) return Moment{*n};
    } else if (axis == "samples") {
        if (const auto n = integer(v)) return Moment{std::uint64_t(*n)};
    } else if (axis == "seconds" || axis == "quantity") {
        if (v->kind == Json::Num) return Moment{0, std::strtod(v->text.c_str(), nullptr)};
    } else if (axis == "superdense" && v->kind == Json::List && v->list.size() == 2 && v->list[0].kind == Json::Num) {
        if (const auto n = integer(&v->list[1])) return Moment{0, std::strtod(v->list[0].text.c_str(), nullptr), *n};
    }
    return {};
}

// ---- SHA-256 (FIPS 180-4) ----------------------------------------------------------------
class Sha256 {  // of data that comes in pieces
public:
    Sha256() {
        // The constants are the first 32 bits of the fractions of the cube and square roots of the first primes.
        for (int found = 0, n = 2; found < 64; ++n) {
            bool prime = true;
            for (int d = 2; d * d <= n; ++d) prime = prime && n % d != 0;
            if (!prime) continue;
            const auto fraction = [](long double r) { return std::uint32_t((r - std::floor(r)) * 4294967296.0L); };
            if (found < 8) h_[found] = fraction(std::sqrt((long double)n));
            k_[found++] = fraction(std::cbrt((long double)n));
        }
    }
    void add(string_view piece) {
        size_ += piece.size();
        if (!rest_.empty()) {  // fill the block that was begun
            const std::size_t n = std::min(64 - rest_.size(), piece.size());
            rest_ += piece.substr(0, n);
            piece.remove_prefix(n);
            if (rest_.size() < 64) return;
            block(rest_.data());
            rest_.clear();
        }
        for (; piece.size() >= 64; piece.remove_prefix(64)) block(piece.data());
        rest_ = piece;
    }
    string end() {
        const std::uint64_t bits = size_ * 8;
        string last = "\x80";
        while ((rest_.size() + last.size()) % 64 != 56) last += '\0';
        for (int s = 56; s >= 0; s -= 8) last += char(bits >> s);
        add(last);
        string out;
        char b[9];
        for (const auto x : h_) { std::snprintf(b, sizeof b, "%08x", x); out += b; }
        return out;
    }

private:
    std::array<std::uint32_t, 64> k_{};
    std::array<std::uint32_t, 8> h_{};
    std::uint64_t size_ = 0;
    string rest_;

    static std::uint32_t rot(std::uint32_t x, int n) { return x >> n | x << (32 - n); }
    void block(const char* m) {
        std::uint32_t w[64];
        for (int i = 0; i < 16; ++i)
            w[i] = std::uint32_t(std::uint8_t(m[4 * i])) << 24 | std::uint32_t(std::uint8_t(m[4 * i + 1])) << 16 |
                   std::uint32_t(std::uint8_t(m[4 * i + 2])) << 8 | std::uint8_t(m[4 * i + 3]);
        for (int i = 16; i < 64; ++i)
            w[i] = w[i - 16] + (rot(w[i - 15], 7) ^ rot(w[i - 15], 18) ^ w[i - 15] >> 3) + w[i - 7] +
                   (rot(w[i - 2], 17) ^ rot(w[i - 2], 19) ^ w[i - 2] >> 10);
        auto v = h_;
        for (int i = 0; i < 64; ++i) {
            const std::uint32_t t1 = v[7] + (rot(v[4], 6) ^ rot(v[4], 11) ^ rot(v[4], 25)) + ((v[4] & v[5]) ^ (~v[4] & v[6])) + k_[i] + w[i];
            const std::uint32_t t2 = (rot(v[0], 2) ^ rot(v[0], 13) ^ rot(v[0], 22)) + ((v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]));
            v = {t1 + t2, v[0], v[1], v[2], v[3] + t1, v[4], v[5], v[6]};
        }
        for (int i = 0; i < 8; ++i) h_[i] += v[i];
    }
};

fs::file_type typeOf(const fs::path& p) {  // a link is not followed; none when it cannot be known, for want of permission say
    std::error_code why;
    return fs::symlink_status(p, why).type();
}
std::optional<string> slurp(const fs::path& p) {
    std::ifstream in(p, std::ios::binary);
    if (!in) return {};
    return string(std::istreambuf_iterator<char>(in), {});
}
std::optional<string> gunzip(const string& in) {  // every member of the file
    string out;
    std::size_t at = 0;
    if (in.empty()) return out;
    while (at < in.size()) {
        if (at > 0 && in.find_first_not_of('\0', at) == string::npos) break;  // zeros after the last member
        z_stream z{};
        if (inflateInit2(&z, 15 + 16) != Z_OK) return {};
        z.next_in = reinterpret_cast<Bytef*>(const_cast<char*>(in.data() + at));
        z.avail_in = uInt(in.size() - at);
        int r = Z_OK;
        char b[65536];
        while (r == Z_OK) {
            z.next_out = reinterpret_cast<Bytef*>(b);
            z.avail_out = sizeof b;
            r = inflate(&z, Z_NO_FLUSH);
            out.append(b, sizeof b - z.avail_out);
        }
        at = in.size() - z.avail_in;
        inflateEnd(&z);
        if (r != Z_STREAM_END) return {};
    }
    return out;
}

// ---- the database ------------------------------------------------------------------------
struct Fault { string code; std::size_t line = 0; };
struct Field { string type; bool optional; };

// What sections 7 and 8 say of a member of the data: its name, whether each record has it, and its type or its values.
struct Member {
    string name;
    bool asked;
    string type;
    std::set<string> values{};
    bool takes(const Json& v) const {
        if (type.empty()) return isStr(&v) && values.contains(v.text);
        return type == "printed" ? printedUpTo(&v).has_value() : fits(type, v);
    }
};
const std::vector<Member>& members(const string& kind) {
    static const std::set<string> results{"pass", "vacuous", "fail", "disabled", "killed", "pending"};
    static const std::set<string> severities{"info", "warning", "error", "fatal"}, speakers{"task", "uvm", "tool", "unknown"};
    static const std::map<string, std::vector<Member>> all{
        {"assert.attempt", {{"result", true, "", results}, {"expression", false, "text"}, {"antecedents", false, "json"}, {"antecedents_left_out", false, "int"}}},
        {"assert.count", {{"result", true, "", results}, {"count", true, "uint"}}},
        {"force",
         {{"action", true, "", {"force", "assign", "deposit"}},
          {"value", true, "bits"},
          {"by", true, "", {"statement", "vpi", "uvm", "control", "unknown"}},
          {"after", false, "bits"}}},
        {"message",
         {{"severity", true, "", severities}, {"text", true, "text"}, {"by", true, "", speakers}, {"id", false, "text"}, {"printed", false, "printed"}}},
        {"message.count", {{"severity", true, "", severities}, {"by", true, "", speakers}, {"count", true, "uint"}, {"id", false, "text"}}},
        {"uvm.transaction", {{"name", true, "text"}, {"type", true, "text"}, {"attributes", false, "json"}}},
        {"link",
         {{"from", true, "json"},
          {"to", true, "json"},
          {"relation", true, "", {"active_during", "reads", "drives", "same_as", "made_from", "replay_of", "covers", "may_explain"}},
          {"certainty", true, "", {"observed", "derived", "candidate"}},
          {"by", true, "text"}}}};
    static const std::vector<Member> none;
    const auto of = all.find(kind);
    return of == all.end() ? none : of->second;
}

class Reader {
public:
    explicit Reader(fs::path folder) : folder_(std::move(folder)) {}

    std::vector<string> read() {
        std::vector<string> out;
        try {
            manifest();
        } catch (const Fault& f) {
            return {"open refused " + f.code};
        }
        if (!closed_) notes_.emplace("not-closed", "manifest");
        for (const char* kind : {"append", "optional"})  // no feature is known yet
            for (const auto& f : m_.get("features")->get(kind)->list) notes_.emplace(string("feature-") + kind, f.text);
        unlisted();
        std::map<string, string> raw;
        static const std::set<string> roles{"stream", "waveform", "design", "result", "coverage", "formal", "log", "attachment"};
        for (const auto& p : m_.get("parts")->list) {
            const string &id = p.get("id")->text, &role = p.get("role")->text;
            if (!roles.contains(role)) notes_.emplace("role-unknown", id);
            string state = "external";
            if (!external(p)) try {
                    string content = bytes(p, role == "stream");
                    if (role == "stream") raw[id] = std::move(content);
                    sound_.insert(id);
                    state = "ok";
                } catch (const Fault& f) {
                    errors_.emplace(f.code, id);
                    state = "unreadable";
                }
            out.push_back("part " + id + " " + role + " " + state);
        }
        std::set<string> spans;
        if (m_.get("recorded"))
            for (const auto& r : m_.get("recorded")->list) {
                spans.insert(r.get("part")->text);
                out.push_back("span " + r.get("part")->text + " " + r.get("axis")->text + " from=" + spell(*r.get("from")) + " to=" +
                              spell(*r.get("to")) + (r.get("scopes") ? " scopes=" + spell(*r.get("scopes")) : ""));
            }
        for (const auto& [id, p] : parts_)
            if (p->get("role")->text == "waveform" && !spans.contains(id)) notes_.emplace("span-unknown", id);
        if (const Json* sources = m_.get("sources")) {
            if (sources->get("revision")) out.push_back("revision " + spell(*sources->get("revision")));
            for (const auto& f : sources->get("files")->list) out.push_back("source " + spell(*f.get("file")) + " " + f.get("sha256")->text);
        }
        std::vector<std::pair<string, Json>> links;
        static const std::map<string, int> kinds{{"assert.attempt", 1}, {"assert.count", 1},    {"force", 1}, {"message", 1},
                                                 {"message.count", 1},  {"uvm.transaction", 1}, {"link", 1}};
        for (const auto& s : m_.get("streams")->list) {
            const string &id = s.get("id")->text, &kind = s.get("kind")->text, &part = s.get("part")->text;
            const auto known = kinds.find(kind);
            if (known == kinds.end()) notes_.emplace("kind-unknown", id);
            else if (*integer(s.get("version")) > known->second) notes_.emplace("kind-version", id);
            objects_.clear();
            lines_.clear();
            parents_.clear();
            printed_.clear();
            ends_.clear();
            bool ok = raw.contains(part);
            if (ok) try {
                    log(s, std::exchange(raw[part], {}));
                } catch (const Fault& f) {
                    errors_.emplace(f.code, id + (f.line ? ":" + std::to_string(f.line) : ""));
                    ok = false;
                }
            if (!ok) {
                out.push_back("stream " + id + " " + kind + " unreadable");
                continue;
            }
            counts_[id] = lines_.size();
            out.push_back("stream " + id + " " + kind + " " + std::to_string(lines_.size()) + " records, kept " + s.get("kept")->text);
            out.insert(out.end(), std::move_iterator(lines_.begin()), std::move_iterator(lines_.end()));
            for (auto& data : ends_) links.emplace_back(id, std::move(data));
        }
        for (const auto& [id, data] : links)
            for (const char* key : {"from", "to"})
                if (data.get(key)) reference(id, *data.get(key));
        std::vector<string> head{closed_ && errors_.empty() ? "open complete" : "open incomplete"};
        for (const auto& [c, w] : errors_) head.push_back("error " + c + " " + w);
        for (const auto& [c, w] : notes_) head.push_back("note " + c + " " + w);
        head.insert(head.end(), out.begin(), out.end());
        return head;
    }

private:
    fs::path folder_;
    Json m_;
    bool closed_ = false;
    std::map<string, string> axes_;
    std::map<string, const Json*> parts_;
    std::map<string, std::size_t> counts_;
    std::set<string> sound_;                       // the parts that could be read
    std::map<string, std::optional<Json>> values_;  // those that a pointer leads into, when they are JSON
    std::map<string, std::uint64_t> lengths_;       // how many lines those have that a line is named of
    std::set<std::pair<string, string>> errors_, notes_;
    // Of the log that is being read: the objects, the line of each record, the parents that they name, the data of links,
    // and where its messages are printed: a part, and the last line of the message there.
    std::vector<Json> objects_, ends_;
    std::vector<string> lines_;
    std::vector<std::optional<std::int64_t>> parents_;
    std::vector<std::pair<string, std::int64_t>> printed_;

    static void need(bool ok) { if (!ok) throw Fault{"manifest-field"}; }
    static bool external(const Json& p) { return p.get("external") && p.get("external")->flag; }
    static bool dicts(const Json* v) {
        return v && v->kind == Json::List && std::all_of(v->list.begin(), v->list.end(), [](const Json& e) { return e.kind == Json::Dict; });
    }
    const string* axis(const Json* v) const {
        const auto at = isStr(v) ? axes_.find(v->text) : axes_.end();
        return at == axes_.end() ? nullptr : &at->second;
    }
    static bool boolean(const Json* v) { return !v || v->kind == Json::Bool; }

    void manifest() {
        const fs::path path = folder_ / "manifest.json";
        const auto raw = typeOf(path) == fs::file_type::regular ? slurp(path) : std::nullopt;
        if (!raw) throw Fault{"manifest-missing"};
        try {
            m_ = Parser(*raw).all();
        } catch (const Bad&) {
            throw Fault{"manifest-json"};
        }
        if (m_.kind != Json::Dict) throw Fault{"manifest-json"};
        if (!isStr(m_.get("schema")) || m_.get("schema")->text != "kirima-db.run/1") throw Fault{"schema"};
        const Json* features = m_.get("features");
        need(features && features->kind == Json::Dict);
        for (const char* k : {"required", "append", "optional"}) {
            const Json* l = features->get(k);
            need(l && l->kind == Json::List && std::all_of(l->list.begin(), l->list.end(), [](const Json& e) { return ident(&e); }));
        }
        if (!features->get("required")->list.empty()) throw Fault{"feature"};  // none is known yet

        const auto oneOf = [](const Json* v, std::set<string> words) { return isStr(v) && words.contains(v->text); };
        need(oneOf(m_.get("state"), {"open", "closed"}) && oneOf(m_.get("keep"), {"summary", "failure", "all"}));
        need(m_.get("writer") && word(m_.get("writer")->get("name")) && word(m_.get("writer")->get("version")));
        for (const char* k : {"axes", "parts", "streams"}) need(dicts(m_.get(k)));
        for (const char* k : {"maps", "recorded"}) need(!m_.get(k) || dicts(m_.get(k)));
        if (const Json* sources = m_.get("sources")) {
            need(sources->kind == Json::Dict && dicts(sources->get("files")) && (!sources->get("revision") || word(sources->get("revision"))));
            std::set<string> once;
            for (const auto& f : sources->get("files")->list)
                need(word(f.get("file")) && fileName(f.get("file")) && digest(f.get("sha256")) && once.insert(f.get("file")->text).second);
        }
        closed_ = m_.get("state")->text == "closed";
        bool paths = true, unique = true;
        for (const auto& p : m_.get("parts")->list) {
            need(ident(p.get("id")) && ident(p.get("role")) && boolean(p.get("external")));
            need(external(p) ? !p.get("path") : isStr(p.get("path")));
            if (closed_ || external(p)) need(integer(p.get("bytes")) && digest(p.get("sha256")));
            unique = parts_.emplace(p.get("id")->text, &p).second && unique;
        }
        for (const auto& a : m_.get("axes")->list) {
            need(ident(a.get("id")) && oneOf(a.get("kind"), {"ticks", "samples", "seconds", "superdense", "quantity"}));
            const string& kind = a.get("kind")->text;
            need(kind != "ticks" || precision(a.get("precision")));
            need(kind != "quantity" || (word(a.get("quantity")) && word(a.get("unit"))));
            if (const Json* clock = a.get("clock")) need(names(clock->get("path")) && oneOf(clock->get("edge"), {"posedge", "negedge"}));
            unique = axes_.emplace(a.get("id")->text, kind).second && unique;
        }
        for (const auto& p : m_.get("parts")->list) need(!p.get("axis") || axis(p.get("axis")));
        std::set<string> streams, used;
        for (const auto& s : m_.get("streams")->list) {
            need(ident(s.get("id")) && kindName(s.get("kind")) && integer(s.get("version"), 1) && (!s.get("axis") || axis(s.get("axis"))));
            need(isStr(s.get("part")) && parts_.contains(s.get("part")->text));
            const Json& p = *parts_[s.get("part")->text];
            need(p.get("role")->text == "stream" && !external(p) && oneOf(s.get("kept"), {"all", "some"}));
            need(!closed_ || integer(s.get("records")));
            unique = streams.insert(s.get("id")->text).second && unique;
            unique = used.insert(s.get("part")->text).second && unique;
        }
        for (const auto& p : m_.get("parts")->list) need(p.get("role")->text != "stream" || used.contains(p.get("id")->text));
        if (m_.get("recorded"))
            for (const auto& r : m_.get("recorded")->list) {
                need(isStr(r.get("part")) && parts_.contains(r.get("part")->text) && axis(r.get("axis")));
                const auto from = moment(*axis(r.get("axis")), r.get("from")), to = moment(*axis(r.get("axis")), r.get("to"));
                need(from && to && *from <= *to);
                if (const Json* scopes = r.get("scopes")) {
                    need(scopes->kind == Json::List);
                    for (const auto& n : scopes->list) need(names(&n));
                }
            }
        std::map<string, string> lies;  // a part has one axis: its own, or that of its stream
        for (const auto& p : m_.get("parts")->list)
            if (p.get("axis")) lies.emplace(p.get("id")->text, p.get("axis")->text);
        for (const auto& s : m_.get("streams")->list) lies.insert_or_assign(s.get("part")->text, s.get("axis") ? s.get("axis")->text : "");
        if (m_.get("recorded"))
            for (const auto& r : m_.get("recorded")->list)
                need(lies.emplace(r.get("part")->text, r.get("axis")->text).first->second == r.get("axis")->text);
        if (m_.get("maps"))
            for (const auto& t : m_.get("maps")->list) {
                for (const char* k : {"from", "to"}) {
                    const string* a = axis(t.get(k));
                    need(a && (*a == "ticks" || *a == "samples"));
                }
                need(integer(t.get("scale"), 1) && integer(t.get("offset"), -kBig));
                const bool asked = *axis(t.get("from")) == "samples" && *axis(t.get("to")) == "ticks";
                need(point(t.get("point")) || (!asked && !t.get("point")));
            }
        std::set<string> files;
        for (const auto& p : m_.get("parts")->list) {
            if (!p.get("path")) continue;
            string path = p.get("path")->text;
            paths = paths && goodPath(path);
            for (char& c : path) if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
            const string first = split(path)[0];
            paths = paths && first != "index.sqlite" && first != "extensions" && first != "manifest.json";
            unique = files.insert(path).second && unique;
        }
        if (!paths) throw Fault{"path"};
        if (!unique) throw Fault{"duplicate-id"};
    }

    // The bytes of a part, when they are to be kept. It is checked in pieces, since a waveform may be large.
    string bytes(const Json& p, bool keep = true) const {
        fs::path at = folder_;
        for (const auto& name : split(p.get("path")->text)) {
            at /= name;
            if (typeOf(at) == fs::file_type::symlink) throw Fault{"part-missing"};
        }
        std::ifstream in;
        if (typeOf(at) == fs::file_type::regular) in.open(at, std::ios::binary);
        if (!in.is_open()) throw Fault{"part-missing"};
        string kept, piece(1 << 20, '\0');
        std::uint64_t size = 0;
        Sha256 sum;
        while (in.read(piece.data(), piece.size()), in.gcount() > 0) {
            const string_view got(piece.data(), in.gcount());
            size += got.size();
            sum.add(got);
            if (keep) kept += got;
        }
        if (in.bad()) throw Fault{"part-missing"};
        if (const auto n = integer(p.get("bytes")); n && std::uint64_t(*n) != size) throw Fault{"part-size"};
        if (p.get("sha256") && (!isStr(p.get("sha256")) || sum.end() != p.get("sha256")->text)) throw Fault{"part-digest"};
        return kept;
    }

    void unlisted() {
        std::set<string> listed{"manifest.json"};
        for (const auto& [id, p] : parts_) if (p->get("path")) listed.insert(p->get("path")->text);
        for (const auto& e : fs::recursive_directory_iterator(folder_, fs::directory_options::skip_permission_denied)) {
            if (typeOf(e.path()) == fs::file_type::directory) continue;
            const string path = e.path().lexically_relative(folder_).generic_string(), first = split(path)[0];
            if (!listed.contains(path) && first != "index.sqlite" && first != "extensions") notes_.emplace("file-unlisted", shown(path));
        }
    }

    void log(const Json& stream, string raw) {
        const string &id = stream.get("id")->text, &path = parts_.at(stream.get("part")->text)->get("path")->text;
        if (path.ends_with(".gz")) {
            auto plain = gunzip(raw);
            if (!plain) throw Fault{"log-gzip"};
            raw = std::move(*plain);
        }
        const string* time = axis(stream.get("axis"));
        std::map<string, Field> fields;
        std::size_t number = 0;
        bool ended = false;
        for (std::size_t at = 0; at < raw.size();) {
            const std::size_t stop = raw.find('\n', at);
            if (stop == string::npos) {
                if (closed_) throw Fault{"log-end", number + 1};
                notes_.emplace("cut-line", id);
                break;
            }
            ++number;
            const string_view line = string_view(raw).substr(at, stop - at);
            at = stop + 1;
            if (ended) throw Fault{"log-end", number};
            Json v;
            try {
                if (line.size() > (1u << 20)) throw Bad{};
                v = Parser(line).all();
                if (v.kind != Json::Dict) throw Bad{};
            } catch (const Bad&) {
                throw Fault{"log-line", number};
            }
            if (number == 1) header(stream, v, fields);
            else if (v.get("n")) record(stream, v, time, fields, number);
            else if (v.get("def")) {
                const auto n = integer(v.get("def"));
                if (!n || std::size_t(*n) != objects_.size() || !ident(v.get("type")) || !names(v.get("path")) ||
                    (v.get("source") && !source(v.get("source"))) || (v.get("range") && !range(v.get("range"))))
                    throw Fault{"log-object", number};
                objects_.push_back(v);
            } else if (v.get("end")) {
                const auto n = integer(v.get("end"));
                if (!n || std::size_t(*n) != lines_.size()) throw Fault{"log-end", number};
                ended = true;
            } else notes_.emplace("line-unknown", id);
        }
        if (closed_ && number == 0) throw Fault{"log-header", 1};
        if (closed_ && !ended) throw Fault{"log-end", number + 1};
        if (closed_ && std::size_t(*integer(stream.get("records"))) != lines_.size()) throw Fault{"log-end", number};
        for (const auto& n : parents_)  // now that all are there: a parent ends after its children
            if (!n || std::size_t(*n) >= lines_.size()) notes_.emplace("ref-missing", id);
        for (const auto& [part, last] : printed_)
            if (!parts_.contains(part) || !hasLine(part, last)) notes_.emplace("ref-missing", id);
    }

    static void header(const Json& stream, const Json& v, std::map<string, Field>& fields) {
        const auto same = [&](const char* mine, const char* theirs) {
            const Json *a = v.get(mine), *b = stream.get(theirs);
            return a && b ? isStr(a) && a->text == b->text : !a && !b;
        };
        const auto version = integer(v.get("version"), 1);
        bool ok = same("stream", "id") && same("kind", "kind") && same("axis", "axis") && version &&
                  *version == *integer(stream.get("version")) && v.get("fields") && v.get("fields")->kind == Json::List;
        static const std::set<string> types{"text", "int", "uint", "number", "bool", "bits", "json"};
        if (ok)
            for (const auto& f : v.get("fields")->list)
                ok = ok && word(f.get("name")) && isStr(f.get("type")) && types.contains(f.get("type")->text) && boolean(f.get("optional")) &&
                     fields.emplace(f.get("name")->text, Field{f.get("type")->text, f.get("optional") && f.get("optional")->flag}).second;
        if (!ok) throw Fault{"log-header", 1};
    }

    void record(const Json& stream, const Json& v, const string* time, const std::map<string, Field>& fields, std::size_t line) {
        const string &id = stream.get("id")->text, &kind = stream.get("kind")->text;
        const auto n = integer(v.get("n"));
        if (!n || std::size_t(*n) != lines_.size()) throw Fault{"log-number", line};
        if (v.get("object")) {
            const auto o = integer(v.get("object"));
            if (!o || std::size_t(*o) >= objects_.size()) throw Fault{"log-object", line};
        }
        const Json *at = v.get("at"), *to = v.get("to"), *told = v.get("told");
        bool ok = time ? moment(*time, at).has_value() : !at && !to && !told;
        if (ok && time) {  // at <= to <= told, of those that are there
            Moment last = *moment(*time, at);
            for (const Json* next : {to && to->kind == Json::Null ? nullptr : to, told}) {
                if (!next || !ok) continue;
                const auto m = moment(*time, next);
                ok = m && last <= *m;
                if (ok) last = *m;
            }
        }
        ok = ok && (!v.get("region") || word(v.get("region"))) && (!v.get("order") || integer(v.get("order")));
        if (!ok) throw Fault{"log-time", line};
        const Json* data = v.get("data");
        if ((v.get("source") && !source(v.get("source"))) || (data && data->kind != Json::Dict)) throw Fault{"log-field", line};
        for (const auto& [name, f] : fields) {
            const Json* d = data ? data->get(name) : nullptr;
            if (d ? !fits(f.type, *d) : !f.optional) throw Fault{"log-field", line};
        }
        if (data)
            for (const auto& [name, d] : data->dict)
                if (!fields.contains(name)) notes_.emplace("field-undeclared", id);
        for (const auto& member : members(kind)) {
            const Json* d = data ? data->get(member.name) : nullptr;
            if (d ? !member.takes(*d) : member.asked) notes_.emplace(d ? "value-unknown" : "field-missing", id);
        }
        string text = "record " + id + "#" + v.get("n")->text;
        for (const char* key : {"at", "to", "told", "region", "order"})
            if (v.get(key)) text += string(" ") + key + "=" + spell(*v.get(key));
        if (v.get("object")) {
            const Json& o = objects_[*integer(v.get("object"))];
            text += " object=" + o.get("type")->text + spell(*o.get("path")) + (o.get("range") ? spell(*o.get("range")) : "");
        }
        lines_.push_back(text + " data=" + (data ? spell(*data) : "{}"));
        if (kind == "uvm.transaction" && data && data->get("parent")) parents_.push_back(integer(data->get("parent")));
        if (kind == "link") ends_.push_back(data ? *data : Json{});
        if (kind == "message" && data)
            if (auto place = printedUpTo(data->get("printed"))) printed_.push_back(std::move(*place));
    }

    bool signal(const Json& ref) const {
        if (!names(ref.get("signal")) || (ref.get("range") && !range(ref.get("range")))) return false;
        if (!ref.get("axis") && !ref.get("at")) return !ref.get("point");
        const string* kind = axis(ref.get("axis"));
        if (!kind || !moment(*kind, ref.get("at"))) return false;
        return ref.get("point") ? point(ref.get("point")) : *kind != "ticks";
    }

    // Whether a pointer leads to something in a part. One into a part that is external or could not be read is let through.
    bool found(const string& part, const std::vector<string>& names) {
        if (!sound_.contains(part)) return true;
        const auto [at, first] = values_.try_emplace(part);
        if (first) try {
                at->second = Parser(bytes(*parts_[part])).all();
            } catch (const Bad&) {  // no JSON
            } catch (const Fault&) {
            }
        return at->second && follow(&*at->second, names);
    }

    // Whether a part has a line. The last one may lack its LF. A part whose name ends in .gz is taken out of gzip first.
    bool hasLine(const string& part, std::int64_t number) {
        if (!sound_.contains(part)) return true;
        const auto [at, first] = lengths_.try_emplace(part, 0);
        if (first) try {
                std::optional<string> raw = bytes(*parts_[part]);
                if (parts_[part]->get("path")->text.ends_with(".gz")) raw = gunzip(*raw);
                if (raw) at->second = std::count(raw->begin(), raw->end(), '\n') + (!raw->empty() && raw->back() != '\n');
            } catch (const Fault&) {
            }
        return std::uint64_t(number) <= at->second;
    }

    void reference(const string& id, const Json& ref) {
        int forms = 0;
        for (const char* form : {"record", "part", "signal", "source", "run"}) forms += ref.get(form) != nullptr;
        if (forms != 1) notes_.emplace("ref-unknown", id);  // it has the member of one of them
        else if (isStr(ref.get("record"))) {
            const string& r = ref.get("record")->text;
            const std::size_t mark = r.find('#');
            const auto n = mark == string::npos ? std::nullopt : ticks(r.substr(mark + 1));
            const auto s = counts_.find(r.substr(0, mark));
            if (!n || s == counts_.end() || *n >= s->second) notes_.emplace("ref-missing", id);
        } else if (isStr(ref.get("part"))) {
            const string& part = ref.get("part")->text;
            const auto names = ref.get("pointer") ? steps(ref.get("pointer")) : std::vector<string>{};
            const auto line = integer(ref.get("line"), 1);
            if (!names || (ref.get("line") && (ref.get("pointer") || !line))) notes_.emplace("ref-unknown", id);
            else if (!parts_.contains(part) || (ref.get("pointer") && !found(part, *names)) || (line && !hasLine(part, *line)))
                notes_.emplace("ref-missing", id);
        } else if (!(signal(ref) || source(ref.get("source")) || digest(ref.get("run"))))
            notes_.emplace("ref-unknown", id);
    }
};

int main(int argc, char** argv) {
    if (argc != 2) {
        std::fputs("usage: ksdb_dump <name>.ksdb\n", stderr);
        return 3;
    }
    if (std::error_code why; fs::is_regular_file(argv[1], why)) {
        std::fputs("ksdb_dump reads folders only; kirima-db read takes the one-file form too\n", stderr);
        return 3;
    }
    const auto lines = Reader(argv[1]).read();
    for (const auto& line : lines) std::printf("%s\n", line.c_str());
    return lines[0] == "open complete" ? 0 : lines[0].starts_with("open refused") ? 2 : 1;
}
