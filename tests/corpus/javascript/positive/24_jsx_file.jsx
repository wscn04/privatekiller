// EXPECT: 1
// A JavaScript file with JSX.
export function Contact(props) {
  console.log("contact", props.phone);
  return <span>{props.name}</span>;
}
