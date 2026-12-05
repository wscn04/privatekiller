// EXPECT: 1
// An optional-chained logger on this.
export class Payments {
  private logger?: Logger;

  pay(cvv: string): void {
    this.logger?.warn("retrying", { cvv });
  }
}
