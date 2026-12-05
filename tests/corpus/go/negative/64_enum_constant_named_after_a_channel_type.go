package corpus

// EXPECT: 0
// An enum constant: the word before `Email` says it names a kind of channel, not an address.
import "log"

const ChannelTypeEmail = "email"

func notify() {
	log.Print("sending over ", ChannelTypeEmail)
}
