#include <amc/fixedcapacityvector.hpp>
#include <ankerl/unordered_dense.h>
#include <asio.hpp>
#include <cairo/cairo.h>
#include <cairo/cairo-ft.h>
#include <cairo/cairo-pdf.h>
#include <cairo/cairo-svg.h>
#include <dyn/dyn.h>
#include <fluidsynth.h>
#include <fluidsynth/engrave_hooks.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include <glaze/glaze.hpp>
#include <gtest/gtest.h>
#include <gtl/btree.hpp>
#include <hb.h>
#include <hb-ft.h>
#include <lame/lame.h>
#include <FLAC/stream_encoder.h>
#include <opus.h>
#include <opus/opusenc.h>
#include <pixman.h>
#include <png.h>
#include <pugixml.hpp>
#include <stb/stb_vorbis.h>
#include <utf8.h>
#include <zlib.h>

#include <stdexcept>
#include <string>

#ifndef ASIO_HAS_THREADS
#error "ASIO_HAS_THREADS must be enabled"
#endif
#ifdef PUGIXML_NO_EXCEPTIONS
#error "pugixml must allow exceptions to unwind across xml_writer"
#endif

struct IncompleteFwd;
using IncompleteRefFn = dyn::Ref<dyn::Fn<void(IncompleteFwd&)>>;
static_assert(sizeof(IncompleteRefFn) == 2 * sizeof(void*));

struct ThrowingWriter : pugi::xml_writer {
    void write(const void*, size_t) override { throw std::runtime_error("stop"); }
};

int main() {
    amc::FixedCapacityVector<int, 4> vec;
    vec.push_back(1);
    ankerl::unordered_dense::map<int, int> umap;
    umap[1] = 2;
    gtl::btree_map<int, int> bmap;
    bmap[1] = 3;
    std::string json = glz::write_json(bmap).value_or("");
    bool valid_utf8 = utf8::is_valid(json.begin(), json.end());

    pugi::xml_document doc;
    doc.append_child("root").append_child("child");
    bool caught = false;
    try {
        ThrowingWriter writer;
        doc.save(writer);
    } catch (const std::runtime_error&) {
        caught = true;
    }

    auto fn = dyn::SmallBox<dyn::FnOnce<int() noexcept>>::from([]() noexcept { return 0; });
    auto* enc = FLAC__stream_encoder_new();
    FLAC__stream_encoder_delete(enc);

    fluid_settings_t* fsettings = new_fluid_settings();
    fluid_synth_t* fsynth = fsettings ? new_fluid_synth(fsettings) : nullptr;
    bool fluid_ok = (fsynth != nullptr);
    if (fsynth) delete_fluid_synth(fsynth);
    if (fsettings) delete_fluid_settings(fsettings);

    const unsigned char bad_ogg[8] = {0};
    int vorbis_err = 0;
    bool vorbis_ok = (stb_vorbis_open_memory(bad_ogg, sizeof(bad_ogg), &vorbis_err, nullptr) == nullptr && vorbis_err != 0);

    FT_Library ft = nullptr;
    bool ft_ok = (FT_Init_FreeType(&ft) == 0 && ft != nullptr);
    if (ft) FT_Done_FreeType(ft);

    cairo_surface_t* surf = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, 8, 8);
    bool cairo_ok = (surf != nullptr && cairo_surface_status(surf) == CAIRO_STATUS_SUCCESS);
    if (surf) cairo_surface_destroy(surf);

    return (valid_utf8 && caught && fluid_ok && vorbis_ok && ft_ok && cairo_ok &&
            zlibVersion() && png_get_libpng_ver(nullptr) && pixman_version_string() &&
            hb_version_string() && get_lame_short_version() &&
            opus_get_version_string() && ope_get_version_string() &&
            ::testing::UnitTest::GetInstance())
        ? (*std::move(fn))()
        : 1;
}
