export const PIPELINE_TYPES = Object.freeze([
  "分析流程",
  "设计流程",
  "执行流程",
  "评估流程",
  "归档流程",
]);

export const PIPELINE_TYPE_OPTIONS = Object.freeze(
  PIPELINE_TYPES.map((value) => Object.freeze({ value, label: value })),
);