export const MODEL_OPTIONS = [
  { value: 'finetune', label: '预训练微调 ResNet50（推荐，准确率 99.44%）', short: '预训练微调' },
  { value: 'scratch', label: '从零训练 ResNet50（准确率 98.33%）', short: '从零训练' },
  { value: 'teacher', label: '教师模型 CNN', short: '教师模型' },
  { value: 'student', label: '学生模型 CNN', short: '学生模型' },
  { value: 'ensemble', label: '集成模型（教师 + 学生）', short: '集成模型' }
]

export function modeLabel(value) {
  const item = MODEL_OPTIONS.find(option => option.value === value)
  return item ? item.short : (value || '-')
}
