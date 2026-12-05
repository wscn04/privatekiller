// EXPECT: 0
// Type declarations mention sensitive fields but log nothing.
interface Credentials {
  password: string;
}

type Props = { email: string };

export function start(): void {
  console.log("ready");
}
