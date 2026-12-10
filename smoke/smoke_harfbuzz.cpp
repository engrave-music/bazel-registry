import harfbuzz;

int main() {
    auto buf = hb::Buffer::create();
    if (!buf) return 1;
    buf.add_utf8("AV", 2, 0, 2);
    buf.guess_segment_properties();
    const auto tag = hb::make_tag('k', 'e', 'r', 'n');
    return (buf.length() == 2 && tag != 0) ? 0 : 1;
}
