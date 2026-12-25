// Минимальный Vulkan compute хост для find4.comp (без внешних зависимостей кроме libvulkan).
// Сборка: g++ -O2 -std=c++17 main.cpp -lvulkan -o vk_find4
// Запуск: ./vk_find4 find4.spv pi_hex.txt needles.txt
//   pi_hex.txt   — строка hex-цифр π (0-9a-f), без пробелов
//   needles.txt  — по одному 4-символьному hex-needle на строку
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>
#include <chrono>

#define VK_CHECK(x) do { VkResult r = (x); if (r != VK_SUCCESS) { \
    fprintf(stderr, "VK error %d at %s:%d\n", (int)r, __FILE__, __LINE__); exit(1);} } while(0)

static std::vector<uint32_t> read_spirv(const char* path) {
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(1); }
    size_t sz = (size_t)f.tellg();
    f.seekg(0);
    std::vector<uint32_t> buf(sz / 4);
    f.read((char*)buf.data(), sz);
    return buf;
}

static std::string read_text(const char* path) {
    std::ifstream f(path);
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(1); }
    std::string s, line;
    while (std::getline(f, line)) {
        while (!line.empty() && (line.back() == '\r' || line.back() == '\n' || line.back() == ' ')) line.pop_back();
        s += line;
    }
    return s;
}

static int hexval(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return 0;
}

int main(int argc, char** argv) {
    const char* spirv_path = argc > 1 ? argv[1] : "find4.spv";
    const char* pi_path    = argc > 2 ? argv[2] : "pi_hex.txt";
    const char* ndl_path   = argc > 3 ? argv[3] : "needles.txt";

    // --- данные
    std::string pi_hex = read_text(pi_path);
    std::vector<uint32_t> pi_nib(pi_hex.size());
    for (size_t i = 0; i < pi_hex.size(); i++) pi_nib[i] = (uint32_t)hexval(pi_hex[i]);
    fprintf(stderr, "pi_hex: %zu символов\n", pi_hex.size());

    std::vector<uint32_t> mask(65536, 0);
    {
        std::ifstream f(ndl_path);
        std::string line; int cnt = 0;
        while (std::getline(f, line)) {
            while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
            if (line.size() < 4) continue;
            uint32_t v = 0;
            for (int k = 0; k < 4; k++) v = (v << 4) | (uint32_t)hexval(line[k]);
            mask[v] = 1; cnt++;
        }
        fprintf(stderr, "needles: %d\n", cnt);
    }

    uint32_t max_out = 1000000;
    std::vector<uint32_t> out(max_out, 0);
    uint32_t counter = 0;

    // --- Vulkan init
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.pApplicationName = "vk_find4"; app.apiVersion = VK_API_VERSION_1_1;
    VkInstanceCreateInfo ici{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    ici.pApplicationInfo = &app;
    VkInstance inst; VK_CHECK(vkCreateInstance(&ici, nullptr, &inst));

    uint32_t ndev = 0; vkEnumeratePhysicalDevices(inst, &ndev, nullptr);
    if (!ndev) { fprintf(stderr, "нет Vulkan-устройств\n"); return 2; }
    std::vector<VkPhysicalDevice> devs(ndev);
    vkEnumeratePhysicalDevices(inst, &ndev, devs.data());

    VkPhysicalDevice phys = VK_NULL_HANDLE; uint32_t qfam = UINT32_MAX;
    for (auto d : devs) {
        VkPhysicalDeviceProperties p; vkGetPhysicalDeviceProperties(d, &p);
        uint32_t nq = 0; vkGetPhysicalDeviceQueueFamilyProperties(d, &nq, nullptr);
        std::vector<VkQueueFamilyProperties> qf(nq);
        vkGetPhysicalDeviceQueueFamilyProperties(d, &nq, qf.data());
        for (uint32_t i = 0; i < nq; i++) {
            if ((qf[i].queueFlags & VK_QUEUE_COMPUTE_BIT) && (qf[i].queueCount > 0)) {
                phys = d; qfam = i;
                fprintf(stderr, "device: %s (type %d, %u queue families)\n", p.deviceName, (int)p.deviceType, nq);
                break;
            }
        }
        if (phys) break;
    }
    if (!phys) { fprintf(stderr, "нет compute-очереди\n"); return 2; }

    float prio = 1.0f;
    VkDeviceQueueCreateInfo qci{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
    qci.queueFamilyIndex = qfam; qci.queueCount = 1; qci.pQueuePriorities = &prio;
    VkDeviceCreateInfo dci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    dci.queueCreateInfoCount = 1; dci.pQueueCreateInfos = &qci;
    VkDevice dev; VK_CHECK(vkCreateDevice(phys, &dci, nullptr, &dev));
    VkQueue queue; vkGetDeviceQueue(dev, qfam, 0, &queue);

    // --- буферы (host-visible, самый простой путь)
    auto make_buf = [&](VkDeviceSize sz, VkBufferUsageFlags usage) {
        VkBufferCreateInfo bci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        bci.size = sz; bci.usage = usage | VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
        bci.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
        VkBuffer buf; VK_CHECK(vkCreateBuffer(dev, &bci, nullptr, &buf));
        VkMemoryRequirements mr; vkGetBufferMemoryRequirements(dev, buf, &mr);

        VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(phys, &mp);
        uint32_t idx = UINT32_MAX;
        for (uint32_t i = 0; i < mp.memoryTypeCount; i++) {
            if ((mr.memoryTypeBits & (1u << i)) &&
                (mp.memoryTypes[i].propertyFlags & (VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)) ==
                 (VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)) { idx = i; break; }
        }
        if (idx == UINT32_MAX) { fprintf(stderr, "нет host-visible памяти\n"); exit(1); }
        VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
        mai.allocationSize = mr.size; mai.memoryTypeIndex = idx;
        VkDeviceMemory mem; VK_CHECK(vkAllocateMemory(dev, &mai, nullptr, &mem));
        VK_CHECK(vkBindBufferMemory(dev, buf, mem, 0));
        struct B { VkBuffer b; VkDeviceMemory m; VkDeviceSize s; };
        return B{buf, mem, sz};
    };

    auto b_pi   = make_buf(pi_nib.size() * 4, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
    auto b_mask = make_buf(mask.size() * 4, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
    auto b_out  = make_buf(out.size() * 4, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
    auto b_cnt  = make_buf(4, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);

    auto upload = [&](auto& b, const void* src, size_t n) {
        void* p; VK_CHECK(vkMapMemory(dev, b.m, 0, n, 0, &p));
        memcpy(p, src, n); vkUnmapMemory(dev, b.m);
    };
    upload(b_pi, pi_nib.data(), pi_nib.size() * 4);
    upload(b_mask, mask.data(), mask.size() * 4);
    upload(b_cnt, &counter, 4);

    // --- дескрипторы
    VkDescriptorSetLayoutBinding bind[4]{};
    for (int i = 0; i < 4; i++) {
        bind[i].binding = i; bind[i].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
        bind[i].descriptorCount = 1; bind[i].stageFlags = VK_SHADER_STAGE_COMPUTE_BIT;
    }
    VkDescriptorSetLayoutCreateInfo dslci{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    dslci.bindingCount = 4; dslci.pBindings = bind;
    VkDescriptorSetLayout dsl; VK_CHECK(vkCreateDescriptorSetLayout(dev, &dslci, nullptr, &dsl));

    VkDescriptorPoolSize psz{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 4};
    VkDescriptorPoolCreateInfo dpci{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    dpci.maxSets = 1; dpci.poolSizeCount = 1; dpci.pPoolSizes = &psz;
    VkDescriptorPool dpool; VK_CHECK(vkCreateDescriptorPool(dev, &dpci, nullptr, &dpool));
    VkDescriptorSetAllocateInfo dsai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
    dsai.descriptorPool = dpool; dsai.descriptorSetCount = 1; dsai.pSetLayouts = &dsl;
    VkDescriptorSet ds; VK_CHECK(vkAllocateDescriptorSets(dev, &dsai, &ds));

    VkDescriptorBufferInfo dbi[4] = {
        {b_pi.b, 0, b_pi.s}, {b_mask.b, 0, b_mask.s},
        {b_out.b, 0, b_out.s}, {b_cnt.b, 0, b_cnt.s}};
    VkWriteDescriptorSet wds[4]{};
    for (int i = 0; i < 4; i++) {
        wds[i].sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;
        wds[i].dstSet = ds; wds[i].dstBinding = i; wds[i].descriptorCount = 1;
        wds[i].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
        wds[i].pBufferInfo = &dbi[i];
    }
    vkUpdateDescriptorSets(dev, 4, wds, 0, nullptr);

    // --- пайплайн
    auto spv = read_spirv(spirv_path);
    VkShaderModuleCreateInfo smci{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
    smci.codeSize = spv.size() * 4; smci.pCode = spv.data();
    VkShaderModule sm; VK_CHECK(vkCreateShaderModule(dev, &smci, nullptr, &sm));

    VkPipelineLayoutCreateInfo plci{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    plci.setLayoutCount = 1; plci.pSetLayouts = &dsl;
    VkPipelineLayout pl; VK_CHECK(vkCreatePipelineLayout(dev, &plci, nullptr, &pl));

    VkComputePipelineCreateInfo cpci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    cpci.stage.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    cpci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT;
    cpci.stage.module = sm; cpci.stage.pName = "main";
    cpci.layout = pl;
    VkPipeline pipe; VK_CHECK(vkCreateComputePipelines(dev, VK_NULL_HANDLE, 1, &cpci, nullptr, &pipe));

    // --- команда
    VkCommandPoolCreateInfo cmdpci{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
    cmdpci.queueFamilyIndex = qfam;
    VkCommandPool cmdp; VK_CHECK(vkCreateCommandPool(dev, &cmdpci, nullptr, &cmdp));
    VkCommandBufferAllocateInfo cbai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
    cbai.commandPool = cmdp; cbai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY; cbai.commandBufferCount = 1;
    VkCommandBuffer cmd; VK_CHECK(vkAllocateCommandBuffers(dev, &cbai, &cmd));
    VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    VK_CHECK(vkBeginCommandBuffer(cmd, &bi));
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipe);
    vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pl, 0, 1, &ds, 0, nullptr);
    uint32_t groups = (uint32_t)((pi_nib.size() + 255) / 256);
    vkCmdDispatch(cmd, groups, 1, 1);
    VK_CHECK(vkEndCommandBuffer(cmd));

    auto t0 = std::chrono::steady_clock::now();
    VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    si.commandBufferCount = 1; si.pCommandBuffers = &cmd;
    VK_CHECK(vkQueueSubmit(queue, 1, &si, VK_NULL_HANDLE));
    VK_CHECK(vkQueueWaitIdle(queue));
    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();

    void* p; VK_CHECK(vkMapMemory(dev, b_cnt.m, 0, 4, 0, &p));
    memcpy(&counter, p, 4); vkUnmapMemory(dev, b_cnt.m);
    printf("GPU hits: %u за %.4f с (%.1f МБ/с)\n", counter, sec,
           (double)pi_nib.size() / sec / 1e6);

    uint32_t show = counter < 10 ? counter : 10;
    if (show) {
        VK_CHECK(vkMapMemory(dev, b_out.m, 0, show * 4, 0, &p));
        uint32_t* o = (uint32_t*)p;
        for (uint32_t i = 0; i < show; i++) printf("  pos=%u\n", o[i]);
        vkUnmapMemory(dev, b_out.m);
    }
    vkDeviceWaitIdle(dev);
    return 0;
}
