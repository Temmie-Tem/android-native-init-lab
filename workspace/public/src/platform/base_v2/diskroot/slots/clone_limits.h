/* One contract for the planner, final seal and both sides of a copy.
 * Bytes are charged per directory entry even for aliases and holes.
 * Keep the original V3 hash envelope for authenticating old selectors. */
#ifndef SLOT_CLONE_LIMITS_H
#define SLOT_CLONE_LIMITS_H
#define SLOT_DEPTH 128U
#define SLOT_ENTRIES 180000U /* includes . and .. in every directory */
#define SLOT_COMPONENT 255U
#define SLOT_LINK_TEXT 4095U
#define SLOT_GROUPS 32768U
#define SLOT_LINKS 65000U
#define SLOT_ATTRIBUTES 0U
#define SLOT_FILE_BYTES (2ULL<<30)
#define SLOT_TREE_BYTES (2ULL<<30)
#define SLOT_BLOCK_BYTES 4096U
#define SLOT_MIN_BLOCKS 2621440ULL
#define SLOT_MIN_INODES 100000ULL
#define SLOT_HEADROOM 4096ULL
#define SLOT_SCAN_MS 120000U
#define SLOT_COPY_MS 180000U
#define SLOT_PATH_BYTES ((SLOT_DEPTH+2)*(SLOT_COMPONENT+1)+1)
#define SLOT_ESCAPED (4*SLOT_PATH_BYTES)
#define SLOT_HASH_SIZE (2*SLOT_GROUPS)
_Static_assert((SLOT_HASH_SIZE & (SLOT_HASH_SIZE-1))==0,"power of two");
_Static_assert(SLOT_COMPONENT<=NAME_MAX && SLOT_LINK_TEXT<PATH_MAX,"target ABI");

static int slot_kind(mode_t mode)
{
    return S_ISDIR(mode) || S_ISREG(mode) || S_ISLNK(mode) || S_ISSOCK(mode);
}
#endif
