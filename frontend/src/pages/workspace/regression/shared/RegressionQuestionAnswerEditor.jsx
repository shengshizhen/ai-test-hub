import { ChevronDown, ChevronUp, Plus, Trash2 } from "lucide-react";

const CLEANUP_THRESHOLD = 2000;

// 空串/仅空白 → 视为「空条目」（保存时会被父层忽略）
const isBlank = (value) => !(value || "").trim();

export default function RegressionQuestionAnswerEditor({
  questions = [],
  expectedAnswers = [],
  onChange,
  questionPlaceholder = "输入问题，可多行",
  answerPlaceholder = "期望答案（留空 = 该题不做内容断言）",
  disabled = false,
  maxRows = 1000,
}) {
  const qs = Array.isArray(questions) ? questions : [];
  const eas = Array.isArray(expectedAnswers) ? expectedAnswers : [];

  // 存量错位：期望答案条数超过问题条数时提示，编辑即截断
  const orphanCount = Math.max(0, eas.length - qs.length);

  // 行数由两者较大者决定，缺的行补空，保证不错位也不丢（超出部分提示）
  const rowCount = Math.max(qs.length, eas.length);
  const rows = Array.from({ length: rowCount }, (_, i) => ({
    question: qs[i] ?? "",
    answer: eas[i] ?? "",
  }));

  function emit(nextRows) {
    // 始终输出两个对齐数组（长度相等）
    const nextQs = nextRows.map((r) => r.question);
    const nextEas = nextRows.map((r) => r.answer);
    onChange?.({ questions: nextQs, expectedAnswers: nextEas });
  }

  function setRow(i, patch) {
    const next = rows.map((r, idx) => (idx === i ? { ...r, ...patch } : r));
    emit(next);
  }

  function addRow() {
    if (rows.length >= maxRows) return;
    emit([...rows, { question: "", answer: "" }]);
  }

  function removeRow(i) {
    emit(rows.filter((_, idx) => idx !== i));
  }

  function move(i, dir) {
    const j = i + dir;
    if (j < 0 || j >= rows.length) return;
    const next = rows.slice();
    [next[i], next[j]] = [next[j], next[i]];
    emit(next);
  }

  // 空行清理：在「添加」/保存前由父层处理，这里提供个便捷导出？不，保留编辑态即可。
  // 此处不做自动清理，避免输入中(如刚添加的行还没打字)被误删。清理由父层在保存前做。

  return (
    <div className="regression-qa-editor">

      {orphanCount > 0 && (
        <p className="regression-qa-warning">
          检测到 {orphanCount} 条无对应问题的历史期望答案，保存后将自动清理。
        </p>
      )}

      <div className="regression-qa-rows">
        {rows.map((row, i) => {
          const qBlank = isBlank(row.question);
          const aBlank = isBlank(row.answer);
          const orphanOnly = qBlank && !aBlank; // 问题为空、却有答案（仅存在于错位数据）
          return (
            <div
              className={`regression-qa-row regression-qa-row-card${orphanOnly ? " regression-qa-row-orphan" : ""}`}
              data-testid="qa-row"
              key={i}
            >
              <div className="regression-qa-card-header">
                <span className="regression-qa-index">第 {i + 1} 条</span>
                <div className="regression-qa-actions">
                  <button type="button" className="regression-qa-icon-btn" title="上移" aria-label="上移" disabled={disabled || i === 0} onClick={() => move(i, -1)}><ChevronUp size={15} /></button>
                  <button type="button" className="regression-qa-icon-btn" title="下移" aria-label="下移" disabled={disabled || i === rows.length - 1} onClick={() => move(i, 1)}><ChevronDown size={15} /></button>
                  <button type="button" className="regression-qa-icon-btn regression-qa-icon-danger" title="删除该条" aria-label="删除" disabled={disabled} onClick={() => removeRow(i)}><Trash2 size={15} /></button>
                </div>
              </div>
              <label className="regression-qa-field">
                <span className="regression-qa-field-label">问题</span>
                <textarea className="regression-qa-textarea regression-qa-textarea-fixed" value={row.question} placeholder={orphanOnly ? "（无对应问题，历史残留）" : questionPlaceholder} disabled={disabled} onChange={(e) => setRow(i, { question: e.target.value })} onBlur={(e) => { const v = e.target.value; if (v !== v.trim()) setRow(i, { question: v.trim() }); }} />
              </label>
              <label className="regression-qa-field">
                <span className="regression-qa-field-label">期望答案</span>
                <textarea className="regression-qa-textarea regression-qa-textarea-fixed" value={row.answer} placeholder={answerPlaceholder} disabled={disabled} onChange={(e) => setRow(i, { answer: e.target.value })} />
              </label>
            </div>);
        })}
      </div>

      <button
        type="button"
        className="btn btn-outline regression-qa-add"
        disabled={disabled || rows.length >= maxRows}
        onClick={addRow}
      >
        <Plus size={15} aria-hidden="true" />
        添加问题
      </button>
      <p className="regression-qa-hint">
        共 {rows.length} 条。每条问答独立展示；期望答案与问题按序号对应，留空表示该题不做内容断言。
      </p>
    </div>
  );
}

export { CLEANUP_THRESHOLD };
