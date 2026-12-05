<?php
// EXPECT: 1
// One request field, named by a sensitive key.
function login($logger, $request): void
{
    $logger->info('login', ['value' => $request->input('password')]);
}
