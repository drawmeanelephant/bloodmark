#!/bin/sh
set -eu

# The source repository is read only. Export the exact commit into a temporary tree.
repo=${1:-"$HOME/dev/boris"}
commit=13c1604c2c00d987b62480da7720e52a3adcbeec
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d "${TMPDIR:-/tmp}/recipe-oracle.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
git -C "$repo" cat-file -e "$commit^{commit}"
git -C "$repo" archive "$commit" | tar -x -C "$tmp"
cp "$here/oracle.zig" "$tmp/src/recipe_oracle_test.zig"
# Zig resolves and verifies the Oliver dependency against the exported lock hash.
cat > "$tmp/build.zig" <<'ZIG'
const std = @import("std");
pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize = b.standardOptimizeOption(.{});
    const oliver = b.dependency("oliver", .{ .target = target, .optimize = optimize }).module("oliver");
    const root = b.createModule(.{ .root_source_file = b.path("src/recipe_oracle_test.zig"), .target = target, .optimize = optimize, .imports = &.{.{ .name = "oliver", .module = oliver }} });
    const tests = b.addTest(.{ .root_module = root });
    b.getInstallStep().dependOn(&b.addRunArtifact(tests).step);
}
ZIG
(cd "$tmp" && zig build --summary all)
