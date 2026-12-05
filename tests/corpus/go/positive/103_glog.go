package corpus

// EXPECT: 1
// glog, including the verbosity-guarded form.
import "github.com/golang/glog"

func login(token string) {
	glog.V(2).Infof("token %s", token)
}
