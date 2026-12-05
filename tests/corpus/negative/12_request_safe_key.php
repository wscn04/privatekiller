<?php
// EXPECT: 0
// A harmless request field.
function page($logger, $request): void
{
    $logger->info('page', ['page' => $request->input('page')]);
}
