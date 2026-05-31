# Start if exists, create if not
$exists = docker ps -a --filter "name=livekit-server" --format "{{.Names}}"
if ($exists -eq "livekit-server") {
    docker start livekit-server
} else {
    docker run --name livekit-server -p 7880:7880 -p 7881:7881 -p 7882:7882/udp livekit/livekit-server --dev --bind 0.0.0.0 --node-ip 127.0.0.1
}