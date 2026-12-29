# RTL compile order, one path per line, relative to the repo root.
# Packages first: every module that imports them must come after.
rtl/pkg/tmac_pkg.sv
rtl/tensor/mac.sv
rtl/tensor/pe.sv
rtl/tensor/systolic_array.sv
rtl/tensor/ctrl.sv
rtl/tensor/skew_feeder.sv
rtl/tensor/tile_engine.sv
rtl/geom/vertex_transform.sv
rtl/geom/persp_divide.sv
rtl/geom/tri_assembly.sv
rtl/geom/geometry.sv
rtl/raster/tri_setup.sv
rtl/raster/pixel_walker.sv
rtl/raster/rasterizer.sv
rtl/video/vga_timing.sv
rtl/video/framebuffer.sv
rtl/video/swap_ctrl.sv
rtl/video/palette.sv
rtl/video/test_pattern.sv
rtl/video/scanout.sv
rtl/video/video.sv
boards/cmod_a7/triangle_demo.sv
boards/cmod_a7/cube_feeder.sv
boards/cmod_a7/cube_demo.sv
