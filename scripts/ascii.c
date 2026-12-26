// SPDX-License-Identifier: GPL-3.0-or-later
// Measure the coverage of the supplied symbol in rectangular terminal cells.
#include <cairo/cairo.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
int main(int argc, char **argv) {
    if (argc != 3) return 1;
    int cols = atoi(argv[1]), rows = atoi(argv[2]);
    if (cols<1 || rows<1 || cols>=50 || rows>=20) return 2;
    cairo_surface_t *s = cairo_image_surface_create_from_png("branding/symbol-white-512.png");
    if (cairo_surface_status(s)!=CAIRO_STATUS_SUCCESS) return 3;
    const uint32_t *data=(const uint32_t*)cairo_image_surface_get_data(s);
    int pitch=cairo_image_surface_get_stride(s)/4;
    for(int row=0; row<rows; ++row) {
        char line[52]={0};
        int end=0;
        for(int col=0; col<cols; ++col) {
            int sum=0,n=0;
            for(int y=row*512/rows;y<(row+1)*512/rows;y++)
                for(int x=35+col*442/cols;x<35+(col+1)*442/cols;x++) {
                    sum+=(data[y*pitch+x]>>24); ++n;
                }
            int k=(sum*10+n*125)/(n*255);
            line[col]=" .:-=+*#%@@"[k];
            if (k) end=col+1;
        }
        line[end]=0;
        puts(line);
    }
    cairo_surface_destroy(s);
}
