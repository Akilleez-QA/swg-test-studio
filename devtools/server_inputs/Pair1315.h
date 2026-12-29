#pragma once
#include "FounderPort1315.h"
#include "Lifecycle1315.h"

namespace qa1315 {
// Private member of the existing supervisor's observer_port_once result.
// The signed host and both founder sessions outlive this nonmovable object.
// Reverse member destruction closes the observer before releasing the Port.
class Pair1315 final {
    FounderPort port;
public:
    Observer1223::Lifecycle1315 native;
    Pair1315(Host &host,Observer1223::Lease const &verified)
        :port(host),native(verified,port) {}
    Pair1315(Pair1315 const &)=delete;
    Pair1315 &operator=(Pair1315 const &)=delete;
};
}
