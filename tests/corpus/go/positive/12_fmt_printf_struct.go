package corpus

// EXPECT: 1
import "fmt"

type User struct{ Email string }

func dump(user *User) {
	fmt.Printf("%v\n", user)
}
