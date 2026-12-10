module;

#include <hb.h>
#ifdef HAVE_FREETYPE
#include <hb-ft.h>
#endif

export module harfbuzz;

import loia.core;

export namespace hb {

using Tag = ::hb_tag_t;
using Codepoint = ::hb_codepoint_t;
using Position = ::hb_position_t;
using Feature = ::hb_feature_t;
using GlyphInfo = ::hb_glyph_info_t;
using GlyphPosition = ::hb_glyph_position_t;
using SegmentProperties = ::hb_segment_properties_t;
using Direction = ::hb_direction_t;
using Script = ::hb_script_t;

inline constexpr loia::u32 feature_global_start = HB_FEATURE_GLOBAL_START;
inline constexpr loia::u32 feature_global_end = HB_FEATURE_GLOBAL_END;

[[nodiscard]] constexpr Tag make_tag(char c1, char c2, char c3, char c4) noexcept {
    return HB_TAG(c1, c2, c3, c4);
}

[[nodiscard]] constexpr Feature make_global_feature(Tag tag, loia::u32 value = 1) noexcept {
    return Feature{tag, value, feature_global_start, feature_global_end};
}

[[nodiscard]] constexpr SegmentProperties default_segment_properties() noexcept {
    return HB_SEGMENT_PROPERTIES_DEFAULT;
}

struct Face {
    inline Face() noexcept = default;
    inline explicit Face(::hb_face_t *raw) noexcept : raw_(raw) {}

    inline ~Face() noexcept { reset(); }

    Face(const Face &) = delete;
    Face &operator=(const Face &) = delete;

    inline Face(Face &&other) noexcept : raw_(other.raw_) { other.raw_ = nullptr; }

    inline Face &operator=(Face &&other) noexcept {
        if (this != &other) {
            reset();
            raw_ = other.raw_;
            other.raw_ = nullptr;
        }
        return *this;
    }

#ifdef HAVE_FREETYPE
    [[nodiscard]] static inline Face from_ft_referenced(::FT_Face ft_face) noexcept {
        return Face(::hb_ft_face_create_referenced(ft_face));
    }
#endif

    inline void reset(::hb_face_t *next = nullptr) noexcept {
        if (raw_ != nullptr) {
            ::hb_face_destroy(raw_);
        }
        raw_ = next;
    }

    [[nodiscard]] inline explicit operator bool() const noexcept { return raw_ != nullptr; }
    [[nodiscard]] inline ::hb_face_t *raw() const noexcept { return raw_; }

    [[nodiscard]] inline unsigned int upem() const noexcept { return raw_ != nullptr ? ::hb_face_get_upem(raw_) : 0u; }

private:
    ::hb_face_t *raw_ = nullptr;
};

struct Font {
    inline Font() noexcept = default;
    inline explicit Font(::hb_font_t *raw) noexcept : raw_(raw) {}

    inline ~Font() noexcept { reset(); }

    Font(const Font &) = delete;
    Font &operator=(const Font &) = delete;

    inline Font(Font &&other) noexcept : raw_(other.raw_) { other.raw_ = nullptr; }

    inline Font &operator=(Font &&other) noexcept {
        if (this != &other) {
            reset();
            raw_ = other.raw_;
            other.raw_ = nullptr;
        }
        return *this;
    }

    [[nodiscard]] static inline Font from_face(const Face &face) noexcept {
        return face ? Font(::hb_font_create(face.raw())) : Font();
    }

#ifdef HAVE_FREETYPE
    [[nodiscard]] static inline Font from_ft(::FT_Face ft_face) noexcept {
        return Font(::hb_ft_font_create(ft_face, nullptr));
    }
#endif

    inline void reset(::hb_font_t *next = nullptr) noexcept {
        if (raw_ != nullptr) {
            ::hb_font_destroy(raw_);
        }
        raw_ = next;
    }

    [[nodiscard]] inline explicit operator bool() const noexcept { return raw_ != nullptr; }
    [[nodiscard]] inline ::hb_font_t *raw() const noexcept { return raw_; }

    inline void set_scale(int x_scale, int y_scale) noexcept {
        if (raw_ != nullptr) {
            ::hb_font_set_scale(raw_, x_scale, y_scale);
        }
    }

    [[nodiscard]] inline Position glyph_h_advance(Codepoint glyph) const noexcept {
        return raw_ != nullptr ? ::hb_font_get_glyph_h_advance(raw_, glyph) : 0;
    }

private:
    ::hb_font_t *raw_ = nullptr;
};

struct Buffer {
    inline Buffer() noexcept = default;
    inline explicit Buffer(::hb_buffer_t *raw) noexcept : raw_(raw) {}

    inline ~Buffer() noexcept { reset(); }

    Buffer(const Buffer &) = delete;
    Buffer &operator=(const Buffer &) = delete;

    inline Buffer(Buffer &&other) noexcept : raw_(other.raw_) { other.raw_ = nullptr; }

    inline Buffer &operator=(Buffer &&other) noexcept {
        if (this != &other) {
            reset();
            raw_ = other.raw_;
            other.raw_ = nullptr;
        }
        return *this;
    }

    [[nodiscard]] static inline Buffer create() noexcept { return Buffer(::hb_buffer_create()); }

    inline void reset(::hb_buffer_t *next = nullptr) noexcept {
        if (raw_ != nullptr) {
            ::hb_buffer_destroy(raw_);
        }
        raw_ = next;
    }

    [[nodiscard]] inline explicit operator bool() const noexcept { return raw_ != nullptr; }
    [[nodiscard]] inline ::hb_buffer_t *raw() const noexcept { return raw_; }

    inline void add_utf8(const char *text, int text_length, unsigned int item_offset, int item_length) noexcept {
        if (raw_ != nullptr) {
            ::hb_buffer_add_utf8(raw_, text, text_length, item_offset, item_length);
        }
    }

    inline void add_utf32(const loia::u32 *text, int text_length, unsigned int item_offset, int item_length) noexcept {
        if (raw_ != nullptr) {
            ::hb_buffer_add_utf32(raw_, text, text_length, item_offset, item_length);
        }
    }

    inline void set_direction(Direction direction) noexcept {
        if (raw_ != nullptr) {
            ::hb_buffer_set_direction(raw_, direction);
        }
    }

    inline void set_script(Script script) noexcept {
        if (raw_ != nullptr) {
            ::hb_buffer_set_script(raw_, script);
        }
    }

    inline void set_segment_properties(const SegmentProperties &props) noexcept {
        if (raw_ != nullptr) {
            ::hb_buffer_set_segment_properties(raw_, &props);
        }
    }

    inline void guess_segment_properties() noexcept {
        if (raw_ != nullptr) {
            ::hb_buffer_guess_segment_properties(raw_);
        }
    }

    [[nodiscard]] inline unsigned int length() const noexcept {
        return raw_ != nullptr ? ::hb_buffer_get_length(raw_) : 0u;
    }

    [[nodiscard]] inline loia::Span<const GlyphInfo> glyph_infos() const noexcept {
        unsigned int count = 0;
        const GlyphInfo *data = raw_ != nullptr ? ::hb_buffer_get_glyph_infos(raw_, &count) : nullptr;
        return data != nullptr ? loia::Span<const GlyphInfo>(data, count) : loia::Span<const GlyphInfo>();
    }

    [[nodiscard]] inline loia::Span<const GlyphPosition> glyph_positions() const noexcept {
        unsigned int count = 0;
        const GlyphPosition *data = raw_ != nullptr ? ::hb_buffer_get_glyph_positions(raw_, &count) : nullptr;
        return data != nullptr ? loia::Span<const GlyphPosition>(data, count) : loia::Span<const GlyphPosition>();
    }

private:
    ::hb_buffer_t *raw_ = nullptr;
};

inline void shape(const Font &font, Buffer &buffer, loia::Span<const Feature> features = {}) noexcept {
    if (font && buffer) {
        ::hb_shape(font.raw(), buffer.raw(), features.empty() ? nullptr : features.data(),
                   static_cast<unsigned int>(features.size()));
    }
}

} // namespace hb
