<?php
// EXPECT: 1
// Laravel Log facade, static call.
use Illuminate\Support\Facades\Log;

function store(array $data): void
{
    Log::info('storing', $data['secret']);
}
