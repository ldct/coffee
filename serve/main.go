// Static file server for web/: keep-alive, Range requests (PMTiles) and gzip for text/binary data files.
// Replaces busybox httpd, which closes every connection and gave intermittent 502s behind the exe.dev proxy.
package main

import (
	"compress/gzip"
	"flag"
	"log"
	"net/http"
	"path"
	"strings"
	"time"
)

var gzExt = map[string]bool{".json": true, ".geojson": true, ".bin": true, ".js": true, ".css": true, ".html": true, ".svg": true, "": true}

type gzWriter struct {
	http.ResponseWriter
	gz *gzip.Writer
}

func (w gzWriter) Write(b []byte) (int, error) { return w.gz.Write(b) }
func (w gzWriter) WriteHeader(code int) {
	w.Header().Del("Content-Length")
	w.ResponseWriter.WriteHeader(code)
}

func main() {
	addr := flag.String("addr", ":8000", "listen address")
	dir := flag.String("dir", "web", "directory to serve")
	flag.Parse()
	fs := http.FileServer(http.Dir(*dir))
	h := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		ext := path.Ext(r.URL.Path)
		if strings.HasSuffix(r.URL.Path, "/") || ext == ".html" {
			w.Header().Set("Cache-Control", "no-cache")
		} else {
			w.Header().Set("Cache-Control", "public, max-age=300")
		}
		if gzExt[ext] && r.Header.Get("Range") == "" && strings.Contains(r.Header.Get("Accept-Encoding"), "gzip") {
			w.Header().Set("Content-Encoding", "gzip")
			w.Header().Add("Vary", "Accept-Encoding")
			gz, _ := gzip.NewWriterLevel(w, gzip.BestSpeed)
			defer gz.Close()
			fs.ServeHTTP(gzWriter{w, gz}, r)
			return
		}
		fs.ServeHTTP(w, r)
	})
	srv := &http.Server{Addr: *addr, Handler: h, ReadHeaderTimeout: 10 * time.Second, IdleTimeout: 120 * time.Second}
	log.Printf("serving %s on %s", *dir, *addr)
	log.Fatal(srv.ListenAndServe())
}
