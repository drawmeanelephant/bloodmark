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

test "empty timer refuses" {
    const r = try seam.toMarkdown("Rest for ~{}.\n", a);
    defer r.deinit(a);
    try std.testing.expect(!r.isOk());
}

test "unclosed braces degrade and warn" {
    const r = try seam.toMarkdown("Add @flour{200%g to the bowl.\n", a);
    defer r.deinit(a);
    try std.testing.expect(r.isOk());
    try std.testing.expectEqual(@as(usize, 1), r.warnings.len);
    try std.testing.expect(std.mem.indexOf(u8, r.warnings[0].message, "unclosed-braces") != null);
    try std.testing.expect(std.mem.indexOf(u8, r.markdown, "Add @flour\\{200%g to the bowl.") != null);
}
