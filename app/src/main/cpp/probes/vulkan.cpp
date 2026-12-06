#include "probes/vulkan.h"

#include <dlfcn.h>
#include <vulkan/vulkan.h>

#include <exception>
#include <string>
#include <vector>

namespace droidtells {
namespace {

// libvulkan.so is opened at run time and not linked: a missing loader is a signal ("absent"),
// not a load failure of libdroidtells.so.
class Library {
public:
    explicit Library(const char* name) : handle_(dlopen(name, RTLD_NOW | RTLD_LOCAL)) {}
    ~Library() {
        if (handle_ != nullptr) dlclose(handle_);
    }
    Library(const Library&) = delete;
    Library& operator=(const Library&) = delete;
    void* symbol(const char* name) const { return handle_ == nullptr ? nullptr : dlsym(handle_, name); }
    explicit operator bool() const { return handle_ != nullptr; }

private:
    void* handle_;
};

std::vector<std::string> status(const char* s, std::string message = "") { return {s, std::move(message)}; }

std::string version_string(uint32_t v) {
    return std::to_string(VK_VERSION_MAJOR(v)) + "." + std::to_string(VK_VERSION_MINOR(v)) + "." +
           std::to_string(VK_VERSION_PATCH(v));
}

}  // namespace

std::vector<std::string> collect_vulkan() {
    Library lib("libvulkan.so");
    if (!lib) return status("absent");

    auto get_instance_proc = reinterpret_cast<PFN_vkGetInstanceProcAddr>(lib.symbol("vkGetInstanceProcAddr"));
    if (get_instance_proc == nullptr) return status("error", "libvulkan.so has no vkGetInstanceProcAddr");
    auto create_instance =
        reinterpret_cast<PFN_vkCreateInstance>(get_instance_proc(nullptr, "vkCreateInstance"));
    if (create_instance == nullptr) return status("error", "vkCreateInstance not found");

    VkApplicationInfo app{};
    app.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO;
    app.apiVersion = VK_API_VERSION_1_0;
    VkInstanceCreateInfo info{};
    info.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
    info.pApplicationInfo = &app;

    VkInstance instance = VK_NULL_HANDLE;
    VkResult r = create_instance(&info, nullptr, &instance);
    // Only an incompatible driver means "no Vulkan"; any other failure is an error.
    if (r == VK_ERROR_INCOMPATIBLE_DRIVER) return status("absent");
    if (r != VK_SUCCESS) return status("error", "vkCreateInstance failed: " + std::to_string(r));

    std::vector<std::string> out;
    try {
        auto destroy = reinterpret_cast<PFN_vkDestroyInstance>(get_instance_proc(instance, "vkDestroyInstance"));
        auto enumerate = reinterpret_cast<PFN_vkEnumeratePhysicalDevices>(
            get_instance_proc(instance, "vkEnumeratePhysicalDevices"));
        auto get_props = reinterpret_cast<PFN_vkGetPhysicalDeviceProperties>(
            get_instance_proc(instance, "vkGetPhysicalDeviceProperties"));
        if (enumerate == nullptr || get_props == nullptr) {
            out = status("error", "Vulkan instance functions not found");
        } else {
            uint32_t count = 0;
            r = enumerate(instance, &count, nullptr);
            if (r != VK_SUCCESS && r != VK_INCOMPLETE) {
                out = status("error", "vkEnumeratePhysicalDevices failed: " + std::to_string(r));
            } else if (count == 0) {
                out = status("absent");
            } else {
                std::vector<VkPhysicalDevice> devices(count);
                r = enumerate(instance, &count, devices.data());
                if (r != VK_SUCCESS && r != VK_INCOMPLETE) {
                    out = status("error", "vkEnumeratePhysicalDevices failed: " + std::to_string(r));
                } else {
                    out = status("present");
                    for (uint32_t i = 0; i < count; i++) {
                        VkPhysicalDeviceProperties p{};
                        get_props(devices[i], &p);
                        p.deviceName[VK_MAX_PHYSICAL_DEVICE_NAME_SIZE - 1] = '\0';
                        out.push_back(p.deviceName);
                        out.push_back(std::to_string(static_cast<int>(p.deviceType)));
                        out.push_back(std::to_string(p.vendorID));
                        out.push_back(std::to_string(p.deviceID));
                        out.push_back(version_string(p.apiVersion));
                    }
                }
            }
        }
        if (destroy != nullptr) destroy(instance, nullptr);
    } catch (const std::exception& e) {
        // The instance is leaked on this path only if destroy could not be resolved above.
        auto destroy = reinterpret_cast<PFN_vkDestroyInstance>(get_instance_proc(instance, "vkDestroyInstance"));
        if (destroy != nullptr) destroy(instance, nullptr);
        return status("error", e.what());
    }
    return out;
}

}  // namespace droidtells
