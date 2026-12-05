<?php
// EXPECT: 1
// base64 is an encoding, not a mask.
function store($logger, $password): void
{
    $logger->info('stored ' . base64_encode($password));
}
