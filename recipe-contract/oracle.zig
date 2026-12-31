const std = @import("std");
const seam = @import("cooklang_seam.zig");
const a = std.testing.allocator;

test "preparation and timer" {
    const r = try seam.toMarkdown("Mix @onion{1}(peeled) in #pan for ~{3%minutes}.\n", a);
    defer r.deinit(a);
    try std.testing.expect(r.isOk());
    try std.testing.expectEqualStrings("## Ingredients\n\n- onion — 1 (peeled)\n\n## Cookware\n\n- pan\n\n## Method\n\n1. Mix onion in pan for 3 minutes.\n\n", r.markdown);
    try std.testing.expectEqual(@as(usize, 0), r.warnings.len);
    try std.testing.expectEqualDeep(seam.Recipe{
        .ingredients = &.{.{ .name = "onion", .quantity = .{ .amount = "1", .unit = "" }, .preparation = "peeled", .recipe_ref = "" }},
        .cookware = &.{.{ .name = "pan", .quantity = .{ .amount = "", .unit = "" } }},
        .timers = &.{.{ .name = "", .quantity = .{ .amount = "3", .unit = "minutes" } }},
    }, r.recipe);
}

test "recipe reference" {
    const r = try seam.toMarkdown("Pour over with @./sauces/hollandaise{150%g}.\n", a);
    defer r.deinit(a);
    try std.testing.expect(r.isOk());
    try std.testing.expectEqualStrings("## Ingredients\n\n- [[sauces/hollandaise]] — 150 g\n\n## Method\n\n1. Pour over with hollandaise.\n\n", r.markdown);
    try std.testing.expectEqual(@as(usize, 0), r.warnings.len);
    try std.testing.expectEqualDeep(seam.Recipe{
        .ingredients = &.{.{ .name = "hollandaise", .quantity = .{ .amount = "150", .unit = "g" }, .preparation = "", .recipe_ref = "sauces/hollandaise" }},
    }, r.recipe);
}

test "uppercase recipe reference is normalized by the seam" {
    const r = try seam.toMarkdown("Pour over with @./sauces/Hollandaise{150%g}.\n", a);
    defer r.deinit(a);
    try std.testing.expect(r.isOk());
    try std.testing.expectEqualStrings("## Ingredients\n\n- [[sauces/Hollandaise]] — 150 g\n\n## Method\n\n1. Pour over with Hollandaise.\n\n", r.markdown);
    try std.testing.expectEqual(@as(usize, 0), r.warnings.len);
    try std.testing.expectEqualDeep(seam.Recipe{
        .ingredients = &.{.{ .name = "Hollandaise", .quantity = .{ .amount = "150", .unit = "g" }, .preparation = "", .recipe_ref = "sauces/Hollandaise" }},
    }, r.recipe);
}

test "author URL remains literal Markdown text" {
    const r = try seam.toMarkdown("Visit https://example.com for more.\n", a);
    defer r.deinit(a);
    try std.testing.expect(r.isOk());
    try std.testing.expectEqualStrings("## Method\n\n1. Visit https://example.com for more.\n\n", r.markdown);
    try std.testing.expectEqual(@as(usize, 0), r.warnings.len);
    try std.testing.expectEqual(@as(usize, 0), r.recipe.ingredients.len);
}

test "trailing-space frontmatter is stripped when closed and warned when unclosed" {
    const closed = try seam.toMarkdown("--- \nservings: 4\n---\nMix it.\n", a);
    defer closed.deinit(a);
    try std.testing.expect(closed.isOk());
    try std.testing.expectEqualStrings("## Method\n\n1. Mix it.\n\n", closed.markdown);
    try std.testing.expectEqual(@as(usize, 0), closed.warnings.len);

    const unclosed = try seam.toMarkdown("--- \nservings: 4\n", a);
    defer unclosed.deinit(a);
    try std.testing.expect(unclosed.isOk());
    try std.testing.expectEqual(@as(usize, 1), unclosed.warnings.len);
    try std.testing.expectEqualStrings("unclosed-frontmatter: front matter fence `---` never closed", unclosed.warnings[0].message);
}

test "empty timer refuses" {
    const r = try seam.toMarkdown("Rest for ~{}.\n", a);
    defer r.deinit(a);
    try std.testing.expect(!r.isOk());
    const d = r.diagnostic.?;
    try std.testing.expectEqual(@as(u32, 1), d.line);
    try std.testing.expectEqual(@as(u32, 10), d.column);
    try std.testing.expectEqualStrings("Cooklang timer needs a name or a `{duration}`", d.message);
    try std.testing.expectEqual(@as(usize, 0), r.markdown.len);
}

test "unclosed braces degrade and warn" {
    const r = try seam.toMarkdown("Add @flour{200%g to the bowl.\n", a);
    defer r.deinit(a);
    try std.testing.expect(r.isOk());
    try std.testing.expectEqual(@as(usize, 1), r.warnings.len);
    try std.testing.expectEqual(@as(u32, 1), r.warnings[0].line);
    try std.testing.expectEqual(@as(u32, 11), r.warnings[0].column);
    try std.testing.expectEqualStrings("unclosed-braces: unclosed `{` (no `}` on the line)", r.warnings[0].message);
    try std.testing.expectEqualStrings("## Method\n\n1. Add @flour\\{200%g to the bowl.\n\n", r.markdown);
}

test "multibyte and escaped-newline source maps line 2 column 14" {
    const r = try seam.toMarkdown("Prépare.\nAjoute @flour{200%g\n", a);
    defer r.deinit(a);
    try std.testing.expect(r.isOk());
    try std.testing.expectEqual(@as(usize, 1), r.warnings.len);
    try std.testing.expectEqual(@as(u32, 2), r.warnings[0].line);
    try std.testing.expectEqual(@as(u32, 14), r.warnings[0].column);
    try std.testing.expectEqualStrings("unclosed-braces: unclosed `{` (no `}` on the line)", r.warnings[0].message);
    try std.testing.expectEqualStrings("## Method\n\n1. Prépare. Ajoute @flour\\{200%g\n\n", r.markdown);
}

test "remaining adapter warnings keep exact identities and messages" {
    const prep = try seam.toMarkdown("Add @salt{1}(peeled and never closed.\n", a);
    defer prep.deinit(a);
    try std.testing.expect(prep.isOk());
    try std.testing.expectEqual(@as(usize, 1), prep.warnings.len);
    try std.testing.expectEqual(@as(u32, 1), prep.warnings[0].line);
    try std.testing.expectEqual(@as(u32, 13), prep.warnings[0].column);
    try std.testing.expectEqualStrings("unclosed-preparation: unclosed preparation `(` (no `)` on the line)", prep.warnings[0].message);

    const comment = try seam.toMarkdown("Mix [- never closed\n", a);
    defer comment.deinit(a);
    try std.testing.expect(comment.isOk());
    try std.testing.expectEqual(@as(usize, 1), comment.warnings.len);
    try std.testing.expectEqual(@as(u32, 1), comment.warnings[0].line);
    try std.testing.expectEqual(@as(u32, 5), comment.warnings[0].column);
    try std.testing.expectEqualStrings("unclosed-block-comment: unclosed block comment `[-` (no `-]` in the step)", comment.warnings[0].message);

    const fence = try seam.toMarkdown("---\nservings: 4\n\nMix it.\n", a);
    defer fence.deinit(a);
    try std.testing.expect(fence.isOk());
    try std.testing.expectEqual(@as(usize, 1), fence.warnings.len);
    try std.testing.expectEqual(@as(u32, 1), fence.warnings[0].line);
    try std.testing.expectEqual(@as(u32, 1), fence.warnings[0].column);
    try std.testing.expectEqualStrings("unclosed-frontmatter: front matter fence `---` never closed", fence.warnings[0].message);
}
