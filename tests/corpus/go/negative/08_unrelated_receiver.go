package corpus

// EXPECT: 0

func render(catalog *Catalog, password string) {
	catalog.Info(password)
}
