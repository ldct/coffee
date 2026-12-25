// Static file server for web/: keep-alive, Range requests (PMTiles) and compression for text/binary data files.
// Replaces busybox httpd, which closes every connection and gave intermittent 502s behind the exe.dev proxy.
// Compression: FILE.br or FILE.gz written by compress.py is sent as it is if the client accepts it and it is at least
// as new as FILE; otherwise FILE is gzipped on the fly (BestSpeed).
package main

import (
	"compress/gzip"
	"flag"
	"log"
	"mime"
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

var types = map[string]string{".geojson": "application/geo+json", ".bin": "application/octet-stream", ".json": "application/json",
	".js": "text/javascript; charset=utf-8", ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}

// servePrecompressed sends name+suffix (".br" or ".gz") with Content-Encoding enc, if it exists and isn't older than name.
func servePrecompressed(w http.ResponseWriter, r *http.Request, root http.Dir, name, suffix, enc string) bool {
	src, err := root.Open(name)
	if err != nil {
		return false
	}
	defer src.Close()
	si, err := src.Stat()
	if err != nil || si.IsDir() {
		return false
	}
	f, err := root.Open(name + suffix)
	if err != nil {
		return false
	}
	defer f.Close()
	fi, err := f.Stat()
	if err != nil || fi.ModTime().Before(si.ModTime()) {
		return false
	}
	ct := types[path.Ext(name)]
	if ct == "" {
		ct = mime.TypeByExtension(path.Ext(name))
	}
	w.Header().Set("Content-Type", ct)
	w.Header().Set("Content-Encoding", enc)
	w.Header().Add("Vary", "Accept-Encoding")
	http.ServeContent(w, r, name, fi.ModTime(), f)
	return true
}

func main() {
	addr := flag.String("addr", ":8000", "listen address")
	dir := flag.String("dir", "web", "directory to serve")
	flag.Parse()
	root := http.Dir(*dir)
	fs := http.FileServer(root)
	h := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		ext := path.Ext(r.URL.Path)
		if strings.HasSuffix(r.URL.Path, "/") || ext == ".html" {
			w.Header().Set("Cache-Control", "no-cache")
		} else if r.URL.Query().Get("v") != "" { // ?v= changes whenever the file does (make_pages.py)
			w.Header().Set("Cache-Control", "public, max-age=31536000, immutable")
		} else {
			w.Header().Set("Cache-Control", "public, max-age=300")
		}
		ae := r.Header.Get("Accept-Encoding")
		if gzExt[ext] && r.Header.Get("Range") == "" && (r.Method == http.MethodGet || r.Method == http.MethodHead) {
			name := path.Clean("/" + r.URL.Path)
			if strings.HasSuffix(r.URL.Path, "/") {
				name = path.Join(name, "index.html")
			}
			if strings.Contains(ae, "br") && servePrecompressed(w, r, root, name, ".br", "br") {
				return
			}
			if strings.Contains(ae, "gzip") && servePrecompressed(w, r, root, name, ".gz", "gzip") {
				return
			}
		}
		if gzExt[ext] && r.Header.Get("Range") == "" && strings.Contains(ae, "gzip") {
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
