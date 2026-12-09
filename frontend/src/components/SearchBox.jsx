import { useState, useEffect, useRef, useCallback } from "react";

export default function SearchBox({
  placeholder = "搜索...",
  onSearch,
  debounceMs = 300,
}) {
  const [value, setValue] = useState("");
  const timerRef = useRef(null);
  const onSearchRef = useRef(onSearch);
  onSearchRef.current = onSearch;

  const flush = useCallback((v) => {
    if (onSearchRef.current) onSearchRef.current(v);
  }, []);

  useEffect(() => {
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => flush(value), debounceMs);
    return () => clearTimeout(timerRef.current);
  }, [value, debounceMs, flush]);

  function handleClear() {
    setValue("");
    if (timerRef.current) clearTimeout(timerRef.current);
    flush("");
  }

  return (
    <div className="search-box">
      <span className="search-box-icon">&#128269;</span>
      <input
        type="text"
        className="search-box-input"
        placeholder={placeholder}
        value={value}
        onChange={(e) => setValue(e.target.value)}
      />
      {value && (
        <button
          className="search-box-clear"
          onClick={handleClear}
          aria-label="清除搜索"
        >
          &#10005;
        </button>
      )}
    </div>
  );
}
