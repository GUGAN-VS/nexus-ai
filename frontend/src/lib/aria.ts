/**
 * The id of a form field's help or error line (rendered by `Field` in components/form-bits.tsx).
 * Pass it to the control as `aria-describedby`, so screen readers read the line with the field.
 */
export function describedBy(id: string): string {
  return `${id}-help`
}
