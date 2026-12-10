export class DomainError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "DomainError";
  }
}

export type Currency = "USD" | "EUR" | "BRL";

export interface Money {
  amount: string; // decimal string, never float
  currency: Currency;
}

export function money(amount: string, currency: Currency): Money {
  if (!/^-?\d+(\.\d+)?$/.test(amount)) throw new DomainError(`Invalid money amount: ${amount}`);
  return { amount, currency };
}

export function ensureTenantId(value: string): string {
  if (!value || value.trim().length === 0) throw new DomainError("tenant_id is required");
  return value;
}
