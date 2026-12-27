// SPDX-License-Identifier: AGPL-3.0-or-later
// Freestanding Wasm has no libc. Compile the decoder's integer abs inline.
#pragma once
#define abs __builtin_abs
