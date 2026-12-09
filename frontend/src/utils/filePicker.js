export function openFilePicker(input, accept) {
  if (!input) return;
  input.accept = accept;
  input.click();
}