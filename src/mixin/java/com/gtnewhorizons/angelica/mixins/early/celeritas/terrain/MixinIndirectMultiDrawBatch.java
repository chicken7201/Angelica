package com.gtnewhorizons.angelica.mixins.early.celeritas.terrain;

import com.gtnewhorizons.angelica.rendering.celeritas.IndirectCommandUpload;
import org.embeddedt.embeddium.impl.gl.buffer.GlBufferTarget;
import org.embeddedt.embeddium.impl.gl.buffer.GlBufferUsage;
import org.embeddedt.embeddium.impl.gl.buffer.GlMutableBuffer;
import org.embeddedt.embeddium.impl.gl.device.CommandList;
import org.embeddedt.embeddium.impl.gl.device.IndirectMultiDrawBatch;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(value = IndirectMultiDrawBatch.class, remap = false)
public abstract class MixinIndirectMultiDrawBatch {
    /** Routes CPU command uploads through the storage-buffer allocation path. */
    @Redirect(method = "upload", at = @At(value = "INVOKE", target = "Lorg/embeddedt/embeddium/impl/gl/device/CommandList;uploadData(Lorg/embeddedt/embeddium/impl/gl/buffer/GlMutableBuffer;JJLorg/embeddedt/embeddium/impl/gl/buffer/GlBufferUsage;Lorg/embeddedt/embeddium/impl/gl/buffer/GlBufferTarget;)V"), require = 1)
    private void angelica$uploadCommands(CommandList commands, GlMutableBuffer buffer, long data, long size,
        GlBufferUsage usage, GlBufferTarget target) {
        IndirectCommandUpload.upload(commands, buffer, data, size, usage, target);
    }
}
