package com.gtnewhorizons.angelica.rendering.celeritas;

import com.gtnewhorizons.angelica.glsm.GLSMBuffers;
import com.gtnewhorizons.angelica.glsm.RenderSystem;
import com.gtnewhorizons.angelica.glsm.backend.BackendManager;
import org.embeddedt.embeddium.impl.gl.buffer.GlBufferTarget;
import org.embeddedt.embeddium.impl.gl.buffer.GlBufferUsage;
import org.embeddedt.embeddium.impl.gl.buffer.GlMutableBuffer;
import org.embeddedt.embeddium.impl.gl.device.CommandList;
import org.lwjgl.opengl.GL43;

/** Shares the storage-buffer upload path between CPU and compute-generated draw commands. */
public final class IndirectCommandUpload {
    /** Prevents construction of this upload utility. */
    private IndirectCommandUpload() {}

    /** Uploads cached CPU commands without changing the caller's storage-buffer binding. */
    public static void upload(CommandList commands, GlMutableBuffer buffer, long data, long size,
        GlBufferUsage usage, GlBufferTarget target) {
        if (BackendManager.RENDER_BACKEND.isSDLGPU() || !RenderSystem.supportsSSBO()) {
            commands.uploadData(buffer, data, size, usage, target);
            return;
        }
        final int previous = BackendManager.RENDER_BACKEND.getInteger(GL43.GL_SHADER_STORAGE_BUFFER_BINDING);
        try {
            GLSMBuffers.glBindBuffer(GL43.GL_SHADER_STORAGE_BUFFER, buffer.handle());
            GLSMBuffers.nglBufferData(GL43.GL_SHADER_STORAGE_BUFFER, size, data, usage.getId());
            buffer.setSize(size);
        } finally {
            GLSMBuffers.glBindBuffer(GL43.GL_SHADER_STORAGE_BUFFER, previous);
        }
        commands.bindBuffer(target, buffer);
    }
}
