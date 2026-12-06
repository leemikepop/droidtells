// JNI entry for NativeCollector.collectRaw(): runs the probes and returns flat
// [key, status, value, ...] triples.
#include <android/log.h>
#include <jni.h>

#include <exception>
#include <string>
#include <vector>

#include "probes/abi.h"
#include "probes/props.h"
#include "probes/vulkan.h"

namespace {

constexpr const char* kTag = "droidtells";

jobjectArray to_java(JNIEnv* env, const droidtells::RawSignals& signals) {
    jclass string_class = env->FindClass("java/lang/String");
    if (string_class == nullptr) return nullptr;
    auto size = static_cast<jsize>(signals.size() * 3);
    jobjectArray array = env->NewObjectArray(size, string_class, nullptr);
    if (array == nullptr) return nullptr;
    jsize i = 0;
    for (const auto& s : signals) {
        for (const std::string* item : {&s.key, &s.status, &s.value}) {
            jstring str = env->NewStringUTF(item->c_str());
            if (str == nullptr) return nullptr;  // OutOfMemoryError is pending
            env->SetObjectArrayElement(array, i++, str);
            env->DeleteLocalRef(str);
        }
    }
    return array;
}

}  // namespace

extern "C" JNIEXPORT jobjectArray JNICALL
Java_io_leemikepop_droidtells_collect_NativeCollector_collectRaw(JNIEnv* env, jobject /* this */) {
    droidtells::RawSignals signals;
    try {
        droidtells::collect_abi(signals);
        droidtells::collect_props(signals);
    } catch (const std::exception& e) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "native probes failed: %s", e.what());
        env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), e.what());
        return nullptr;
    }
    return to_java(env, signals);
}

extern "C" JNIEXPORT jobjectArray JNICALL
Java_io_leemikepop_droidtells_collect_GpuCollector_collectVulkanRaw(JNIEnv* env, jobject /* this */) {
    std::vector<std::string> items;
    try {
        items = droidtells::collect_vulkan();
    } catch (const std::exception& e) {
        __android_log_print(ANDROID_LOG_ERROR, kTag, "vulkan probe failed: %s", e.what());
        items = {"error", e.what()};
    }
    jclass string_class = env->FindClass("java/lang/String");
    if (string_class == nullptr) return nullptr;
    jobjectArray array = env->NewObjectArray(static_cast<jsize>(items.size()), string_class, nullptr);
    if (array == nullptr) return nullptr;
    jsize i = 0;
    for (const auto& item : items) {
        jstring str = env->NewStringUTF(item.c_str());
        if (str == nullptr) return nullptr;  // OutOfMemoryError is pending
        env->SetObjectArrayElement(array, i++, str);
        env->DeleteLocalRef(str);
    }
    return array;
}
