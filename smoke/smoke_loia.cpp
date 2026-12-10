import loia;
import loia.xml;

int main() {
    loia::Optional<int> opt = 7;
    if (!opt || *opt != 7) return 1;
    auto parsed = loia::parse_json(loia::format("{{\"v\":{}}}", *opt));
    if (!parsed || (*parsed)["v"].i64_or(0) != 7) return 1;
    auto xml = loia::parse_xml("<root v=\"7\"/>");
    if (!xml || xml->child("root").attribute("v").as_int() != 7) return 1;
    return 0;
}
