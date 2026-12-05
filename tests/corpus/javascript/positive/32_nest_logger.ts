// EXPECT: 1
// A NestJS-style logger on this.
export class AuthService {
  private readonly logger = new Logger(AuthService.name);

  signIn(email: string): void {
    this.logger.log(`sign in ${email}`);
  }
}
