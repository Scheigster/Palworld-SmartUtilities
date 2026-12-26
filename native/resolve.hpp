#pragma once
#include "image.hpp"

namespace native {
struct Targets {
    DWORD holder{}, active{}, pawn{}, size{}, actor{}, pressed{}, worker{}, trainer{}, follow{}, handle{};
    DWORD next{}, previous{}, play{}, order{}, grant{}, field{}, camp{}, reserve{}, assign{}, tick{};
    DWORD presetAdd{}, presetChange{}, presetApply{}, presetServer{}, presetSlots{}, presetPlayer{}, presetHolder{};
    bool presets{};
    bool palette{}, attacks{}, orders{}, bonuses{}, work{};

    explicit Targets(const Image& image) {
        if (!image) return;
        namespace sig = signatures;
        NameQuery nextServer{L"IncrementSelectOtomoID_ToServer"}, nextInternal{L"IncrementSelectOtomoID_Internal"};
        NameQuery prevServer{L"DecrementSelectOtomoID_ToServer"}, prevInternal{L"DecrementSelectOtomoID_Internal"};
        NameQuery maximum{L"GetMaxOtomoNum"}, deployed{L"GetSpawnedOtomoID"};
        NameQuery followAction{L"SetOtomoFollowAction"}, workAction{L"SetOtomoWorkAction"};
        NameQuery campAction{L"SetOtomoBaseCampAction"};
        image.collectNames({&nextServer, &nextInternal, &prevServer, &prevInternal, &maximum, &deployed,
                            &followAction, &workAction, &campAction});
        auto edge = [&](DWORD from, DWORD offset, DWORD to) {
            return from && to && image.relative(from, offset) == to;
        };
        auto event = [&](const Signature& signature, const NameQuery& name, DWORD offset = 0x13) {
            auto slot = image.nameSlot(name);
            return image.find(signature, [&](DWORD rva) { return edge(rva, offset, slot); });
        };

        // Component lookups share their body across classes.
        auto type = image.find(sig::holderClass, [&](DWORD rva) {
            return image.named(image.relative(rva, 0x49), L"PalOtomoHolderComponentBase");
        });
        holder = image.find(sig::holder, [&](DWORD rva) { return edge(rva, 0x18, type); });
        auto local = edge(image.find(sig::owner), 0x87, holder) && image.find(sig::controller);

        auto id = image.find(sig::playerId);
        auto cycle = [&](const NameQuery& server, const NameQuery& internal) {
            auto rpc = event(sig::server, server, 0x17);
            auto change = event(sig::event, internal);
            return image.find(sig::cycle, [&](DWORD rva) {
                return edge(rva, 0xa, id) && edge(rva, 0x14, rpc) && edge(rva, 0x21, change);
            });
        };
        next = cycle(nextServer, nextInternal);
        previous = cycle(prevServer, prevInternal);
        pressed = image.find(sig::pressed);
        palette = local && next && previous && next != previous && edge(image.find(sig::input), 0x42, pressed);

        // Only combat filters need to traverse the party array.
        auto slots = image.find(sig::slots);
        handle = image.find(sig::handle);
        actor = image.find(sig::actor);
        size = event(sig::number, maximum);
        auto party = local && size && edge(slots, 0x42, image.find(sig::contents))
            && edge(actor, 5, slots) && edge(actor, 0x2a, handle);
        presetAdd = image.find(sig::presetAdd);
        presetChange = image.find(sig::presetChange);
        presetApply = image.find(sig::presetApply);
        presetServer = image.find(sig::presetServer);
        presetSlots = image.find(sig::presetSlots);
        presetPlayer = image.find(sig::presetPlayer);
        presetHolder = image.find(sig::presetHolder);
        presets = party && edge(presetSlots, 0x28, image.find(sig::contents))
            && edge(presetAdd, 0x89, presetSlots) && edge(presetChange, 0xd3, presetSlots)
            && edge(presetServer, 0x1ee, presetSlots) && edge(presetServer, 0x241, image.find(sig::presetId))
            && edge(presetApply, 0x2e, presetPlayer) && edge(presetAdd, 0x4f, presetHolder);
        active = image.find(sig::active);
        auto spawned = party && edge(active, 0xa, event(sig::number, deployed))
            && edge(active, 0x14, slots) && edge(active, 0x3f, handle);
        play = image.find(sig::play);
        pawn = image.leaf(sig::pawn);
        attacks = spawned && edge(play, 0x20, pawn);
        order = image.find(sig::order);
        orders = spawned && order;

        auto character = image.find(sig::character);
        auto controller = image.find(sig::controllerOf);
        trainer = image.find(sig::trainer, [&](DWORD rva) {
            return edge(rva, 5, character) && edge(rva, 0x1f, controller);
        });
        grant = image.find(sig::grant);
        bonuses = party && edge(grant, 0x431, trainer);

        worker = image.leaf(sig::worker);
        reserve = image.find(sig::reserve);
        assign = image.find(sig::assign);
        tick = image.find(sig::tick);
        // Two classes register this name. Require the exact slot used by the follow case.
        auto target = image.relative(tick, 0x8fb);
        auto slot = image.nameSlot(followAction, image.relative(target, 0x13));
        follow = image.find(sig::event, [&](DWORD rva) { return edge(rva, 0x13, slot); });
        field = event(sig::event, workAction);
        camp = event(sig::event, campAction);
        work = spawned && trainer && worker && reserve && assign && tick
            && edge(tick, 0x8fb, follow) && edge(tick, 0x922, field) && edge(tick, 0x949, camp)
            && image.workSwitch(tick);
    }
};
}
