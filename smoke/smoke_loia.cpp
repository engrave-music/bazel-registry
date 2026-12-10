import loia;

int main() {
    loia::Optional<int> opt = 7;
    if (!opt || *opt != 7) return 1;
    auto parsed = loia::parse_json(loia::format("{{\"v\":{}}}", *opt));
    if (!parsed || (*parsed)["v"].i64_or(0) != 7) return 1;
    return 0;
}
