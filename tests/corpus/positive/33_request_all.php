<?php
// EXPECT: 1
// The whole request input.
function store($logger, $request): void
{
    $logger->info('store', $request->all());
}
