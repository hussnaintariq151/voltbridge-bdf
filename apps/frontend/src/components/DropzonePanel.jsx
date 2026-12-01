import { useRef, useState } from "react";
import {
  UploadCloud,
  Zap,
  Plus,
  ShieldCheck,
  Loader2,
  Cpu,
  CheckCircle2,
} from "lucide-react";
import { SUPPORTED_EXTENSIONS } from "@bdf/constants";

const HARDWARE_ECOSYSTEM = [
  { name: "Arbin Instruments", ext: ".res", proto: "Jet / ACE Binary", color: "#d97706" },
  { name: "Neware BTS", ext: ".nda / .ndax", proto: "Binary / NDC XML", color: "#059669" },
  { name: "BioLogic EC-Lab", ext: ".mpr / .mpt", proto: "Modular / Locale ASCII", color: "#0284c7" },
  { name: "Maccor Series", ext: ".txt", proto: "Channel TSV / CSV", color: "#7c3aed" },
];

export default function DropzonePanel({
  compact = false,
  isLoading = false,
  uploadProgress = null,
  onFilesDrop,
  onLoadDemo,
}) {
  const [isDragging, setIsDragging] = useState(false);
  const inputRef = useRef(null);

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!isDragging) setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (isLoading) return;
    if (e.dataTransfer?.files?.length) {
      onFilesDrop(e.dataTransfer.files);
    }
  };

  const handleInputChange = (e) => {
    if (e.target.files?.length) {
      onFilesDrop(e.target.files);
      e.target.value = "";
    }
  };

  if (compact) {
    return (
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`vq-compact-dropbar ${isDragging ? "dragging" : ""}`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={SUPPORTED_EXTENSIONS.join(",")}
          onChange={handleInputChange}
          hidden
        />
        <div className="vq-dropbar-info">
          <UploadCloud size={16} className="text-accent" />
          {isLoading && uploadProgress ? (
            <span>
              <strong>
                Harmonizing ({uploadProgress.current}/{uploadProgress.total}):
              </strong>{" "}
              <code>{uploadProgress.fileName}</code>...
            </span>
          ) : (
            <span>
              <strong>Ingest Cycler Files:</strong> Drag &amp; drop mixed{" "}
              <code>.res</code>, <code>.nda</code>, <code>.ndax</code>, <code>.mpr</code>,{" "}
              <code>.mpt</code>, or <code>.txt</code> files here (uploads sequentially with auto-gzip)
            </span>
          )}
        </div>

        <div className="vq-dropbar-btns">
          <button
            type="button"
            className="vq-btn-outline-sm"
            disabled={isLoading}
            onClick={() => inputRef.current?.click()}
          >
            {isLoading ? <Loader2 size={13} className="spin" /> : <Plus size={13} />}
            <span>Add / Upload Files</span>
          </button>
          <button
            type="button"
            className="vq-btn-outline-sm"
            disabled={isLoading}
            onClick={onLoadDemo}
          >
            <Zap size={13} className="text-teal" />
            <span>Reload 4-Vendor Demo</span>
          </button>
        </div>
      </div>
    );
  }

  return (
    <section className="vq-landing-wrap">
      <div className="vq-landing-card">
        <div className="vq-landing-top-strip">
          <span className="vq-enterprise-pill">
            <Cpu size={13} />
            <span>DETERMINISTIC LAB-CORE ENGINE · BDF v1.0.0</span>
          </span>
        </div>

        <div
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          onClick={() => !isLoading && inputRef.current?.click()}
          className={`vq-dropzone-box ${isDragging ? "dragging" : ""}`}
        >
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={SUPPORTED_EXTENSIONS.join(",")}
            onChange={handleInputChange}
            hidden
          />

          <div className="vq-upload-emblem">
            {isLoading ? (
              <Loader2 size={32} className="spin text-accent" />
            ) : (
              <UploadCloud size={32} className="text-accent" />
            )}
          </div>

          <h1 className="vq-hero-title">
            {isLoading
              ? uploadProgress
                ? `Harmonizing (${uploadProgress.current}/${uploadProgress.total}): ${uploadProgress.fileName}`
                : "Harmonizing Raw Cycler Streams..."
              : "Drop Mixed Cycler Files to Harmonize & Analyze"}
          </h1>

          <p className="vq-hero-desc">
            Upload 3–4+ raw test files across different cycler brands simultaneously. Automatic
            magic-byte verification, SI unit scaling, trapezoidal{" "}
            <strong>Capacity Retention</strong>, <strong>Pulse DCIR</strong>, and{" "}
            <strong>Savitzky-Golay dQ/dV</strong> render in seconds.
          </p>

          <div className="vq-cta-group" onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              className="vq-btn-primary"
              disabled={isLoading}
              onClick={() => inputRef.current?.click()}
            >
              <UploadCloud size={17} />
              <span>Select Cycler Files</span>
            </button>

            <button
              type="button"
              className="vq-btn-secondary"
              disabled={isLoading}
              onClick={onLoadDemo}
            >
              <Zap size={17} className="text-teal" />
              <span>Launch 4-Vendor Live Demo</span>
            </button>
          </div>
        </div>

        <div className="vq-hardware-grid">
          {HARDWARE_ECOSYSTEM.map((hw) => (
            <div key={hw.name} className="vq-hw-card">
              <div className="vq-hw-head">
                <span className="vq-hw-dot" style={{ backgroundColor: hw.color }} />
                <strong>{hw.name}</strong>
              </div>
              <div className="vq-hw-meta">
                <code>{hw.ext}</code>
                <span>{hw.proto}</span>
              </div>
            </div>
          ))}
        </div>

        <div className="vq-guarantees-bar">
          <span>
            <ShieldCheck size={14} className="text-teal" /> Magic-Byte Spoof Protection
          </span>
          <span>
            <CheckCircle2 size={14} className="text-teal" /> Zero Vendor Summary Dependency
          </span>
          <span>
            <CheckCircle2 size={14} className="text-teal" /> Official BDF Parquet / CSV / JSON Export
          </span>
        </div>
      </div>
    </section>
  );
}
